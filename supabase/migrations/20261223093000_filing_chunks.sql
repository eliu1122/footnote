-- Filing chunks and their embeddings: the Supabase home of the vector store.
--
-- One row per chunk, keyed by the same stable chunk ID the Chroma store used,
-- so re-ingesting a company replaces its rows instead of duplicating them.
-- Embeddings are all-MiniLM-L6-v2 (384 dimensions), computed on the app side
-- with the same model Chroma uses, so cosine distances - and the 0.60 retrieval
-- floor tuned against them - carry over unchanged.

create extension if not exists vector with schema extensions;

create table public.filing_chunks (
    chunk_id          text primary key,
    chunk_index       integer not null default 0,
    chunk_type        text not null default '',
    table_title       text not null default '',
    ticker            text not null,
    form              text not null default '',
    filing_date       text not null default '',
    period_of_report  text not null default '',
    accession_number  text not null default '',
    section           text not null default '',
    source_url        text not null default '',
    document_name     text not null default '',
    text              text not null,
    embedding         extensions.vector(384) not null,
    updated_at        timestamptz not null default now()
);

comment on table public.filing_chunks is
    'Section-aware chunks of SEC filings with all-MiniLM-L6-v2 embeddings. Written and read by the app server only.';

-- Every read is scoped to one company.
create index filing_chunks_ticker_idx on public.filing_chunks (ticker);

-- Cosine distance, matching the Chroma collection's hnsw:space = cosine.
create index filing_chunks_embedding_idx
    on public.filing_chunks
    using hnsw (embedding extensions.vector_cosine_ops);

-- The app connects as the database owner, which bypasses RLS. Enabling it with
-- no policies keeps the table closed to the public anon/authenticated API keys.
alter table public.filing_chunks enable row level security;
