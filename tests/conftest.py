"""Shared pytest fixtures.

A ``conftest.py`` is auto-discovered by pytest; anything defined here is
available to every test module without importing it. We load the real dataset
once per test session (it's read-only) and hand the same database to every test
that needs it — far cheaper than re-reading the JSON in each test.
"""

from __future__ import annotations

import pytest

from foodscan.database import AdditiveDatabase, load_database


@pytest.fixture(scope="session")
def database() -> AdditiveDatabase:
    """The real ``data/additives.json`` dataset, loaded once for the session."""

    return load_database()
