"""Shared test setup."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _local_vector_store(monkeypatch):
    """Keep every test on local Chroma.

    A developer shell with VECTOR_STORE=supabase would otherwise send test
    chunks - and `reset=True` deletes - to the real Supabase table.
    """
    monkeypatch.delenv("VECTOR_STORE", raising=False)
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
