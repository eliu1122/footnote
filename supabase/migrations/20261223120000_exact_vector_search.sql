-- Search exactly instead of through the HNSW index.
--
-- With identical vectors, the index (ef_search = 40) missed the true nearest
-- chunks for some golden-set questions - for "How much did tariffs cost the
-- company last quarter?" it skipped the three risk-factor chunks at distance
-- 0.51 and returned unrelated ones at 0.58. Filings repeat whole passages
-- across years, and near-duplicate vectors are where HNSW recall drops.
--
-- At this size an exact scan is cheap: ~640 rows per company and at most five
-- companies is ~3,200 rows of 384 floats, about a millisecond. It also matches
-- the local Chroma store's results exactly, which keeps the evaluation baseline
-- valid. Revisit with a tuned index only if the store grows by orders of
-- magnitude.

drop index if exists public.filing_chunks_embedding_idx;
