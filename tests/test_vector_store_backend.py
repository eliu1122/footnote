"""Store selection: which index a process uses must never be a guess."""

from __future__ import annotations

import pytest

from src import vector_store as vs


def test_local_chroma_is_the_default():
    assert vs.store_backend() == "chroma"


def test_supabase_is_chosen_explicitly(monkeypatch):
    monkeypatch.setenv("VECTOR_STORE", " Supabase ")
    assert vs.store_backend() == "supabase"
    assert "Supabase" in vs.describe_store()


def test_an_unknown_store_is_an_error_not_a_fallback(monkeypatch):
    monkeypatch.setenv("VECTOR_STORE", "pinecone")
    with pytest.raises(vs.VectorStoreConfigError, match="not a known store"):
        vs.load_all_chunks()


def test_supabase_without_a_connection_string_fails_clearly(monkeypatch):
    monkeypatch.setenv("VECTOR_STORE", "supabase")
    with pytest.raises(vs.VectorStoreConfigError, match="SUPABASE_DB_URL"):
        vs.indexed_companies()


def test_vector_literal_is_pgvector_text_format():
    assert vs._vector_literal([0.5, -1, 2.25]) == "[0.5,-1.0,2.25]"


class _FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.log.append(("execute", sql, params))

    def executemany(self, sql, rows):
        self.log.append(("executemany", sql, rows))

    def fetchone(self):
        return (1,)


class _FakeConn:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return _FakeCursor(self.log)


def test_supabase_upsert_writes_every_field_and_coerces_chunk_index(monkeypatch):
    log: list = []
    monkeypatch.setattr(vs, "_connect", lambda: _FakeConn(log))
    meta = {field: "" for field in vs.METADATA_FIELDS}
    meta.update(chunk_id="x:1", ticker="NVCT", chunk_index="")

    assert vs.upsert_rows([(meta, "Cash was $5m.", [0.1, 0.2])]) == 1

    kind, sql, rows = log[0]
    assert kind == "executemany" and "on conflict (chunk_id)" in sql
    (row,) = rows
    assert len(row) == len(vs.METADATA_FIELDS) + 2
    assert row[vs.METADATA_FIELDS.index("chunk_index")] == 0
    assert row[-2:] == ("Cash was $5m.", "[0.1,0.2]")
