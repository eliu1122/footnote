"""Copy the local Chroma store into Supabase, then check the two agree.

Run once after creating the `filing_chunks` table:

    SUPABASE_DB_URL=... python -m src.migrate_to_supabase

Embeddings are copied as they are rather than recomputed, so the Supabase rows
are the same vectors Chroma searched. The check afterwards compares row counts
per company and the distances of the top vector hits for every golden-set
question: any mismatch means retrieval would change, and the evaluation
baseline with it. Distances rather than chunk IDs, because identical passages
repeated across filings tie and may come back in either order.

Re-running is safe: rows are upserted by their stable chunk ID.
"""

from __future__ import annotations

import json
import os
import sys
from argparse import ArgumentParser
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "src"

from . import vector_store as vs

GOLDEN_SET = Path(__file__).resolve().parent.parent / "tests" / "golden_set.json"
BATCH = 200


def _golden_questions() -> list[tuple[str, str]]:
    data = json.loads(GOLDEN_SET.read_text(encoding="utf-8"))
    cases = data if isinstance(data, list) else data.get("cases", [])
    default_ticker = (data.get("corpus") or {}).get("ticker", "NVCT") if isinstance(data, dict) else "NVCT"
    return [(c["question"], c.get("ticker") or default_ticker) for c in cases if c.get("question")]


def _with_store(name: str, fn, *args, **kwargs):
    previous = os.environ.get("VECTOR_STORE")
    os.environ["VECTOR_STORE"] = name
    try:
        return fn(*args, **kwargs)
    finally:
        if previous is None:
            os.environ.pop("VECTOR_STORE", None)
        else:
            os.environ["VECTOR_STORE"] = previous


def copy(persist_dir: Path) -> int:
    collection = vs.get_collection(persist_dir)
    total = collection.count()
    if total == 0:
        print(f"Nothing to copy: {persist_dir} is empty.")
        return 0
    copied = 0
    for offset in range(0, total, BATCH):
        rows = collection.get(
            include=["documents", "metadatas", "embeddings"], limit=BATCH, offset=offset
        )
        batch = list(zip(rows["metadatas"], rows["documents"], rows["embeddings"]))
        vs.upsert_rows(batch)
        copied += len(batch)
        print(f"  copied {copied}/{total}")
    return copied


def verify(persist_dir: Path, top_k: int = 10) -> bool:
    ok = True
    local = _with_store("chroma", vs.indexed_companies, persist_dir)
    remote = _with_store("supabase", vs.indexed_companies)
    for ticker in sorted(set(local) | set(remote)):
        here, there = local.get(ticker, {}), remote.get(ticker, {})
        same = here.get("chunks") == there.get("chunks") and here.get("filings") == there.get("filings")
        ok &= same
        print(
            f"  {ticker}: chroma {here.get('chunks', 0)} chunks / {here.get('filings', 0)} filings, "
            f"supabase {there.get('chunks', 0)} / {there.get('filings', 0)}"
            + ("" if same else "   <-- MISMATCH")
        )

    questions = [(q, t) for q, t in _golden_questions() if t in local]
    mismatched = 0
    for question, ticker in questions:
        a = _with_store("chroma", vs.query_vector_store, question, persist_dir, top_k, ticker)
        b = _with_store("supabase", vs.query_vector_store, question, limit=top_k, ticker=ticker)
        # Compare distances, not IDs: filings repeat passages word for word, so
        # identical chunks tie and either store may list them in either order.
        # A distance that differs means a store missed a nearer chunk.
        da = [round(h["distance"], 4) for h in a]
        db = [round(h["distance"], 4) for h in b]
        if da != db:
            mismatched += 1
            print(f"  ranking differs: {question!r}\n    chroma   {da}\n    supabase {db}")
    if questions:
        print(f"  golden-set top-{top_k}: {len(questions) - mismatched}/{len(questions)} questions match")
        ok &= mismatched == 0
    return ok


def main() -> int:
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--persist-dir", type=Path, default=vs.DEFAULT_PERSIST_DIR)
    parser.add_argument("--verify-only", action="store_true", help="Skip the copy.")
    args = parser.parse_args()

    if not args.verify_only:
        print(f"Copying {args.persist_dir} -> Supabase {vs.SUPABASE_TABLE}")
        copy(args.persist_dir)
    print("Verifying")
    if verify(args.persist_dir):
        print("OK: Supabase matches the local store. Set VECTOR_STORE=supabase to use it.")
        return 0
    print("FAILED: the stores disagree - see above. The app is still on Chroma.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
