"""Shared test setup. pytest loads this file automatically.

Every test that asks for `database_url` gets the TEST database from
TEST_DATABASE_URL in .env, emptied first, so IDs start at 1 again.
The real database (DATABASE_URL) is never touched.
"""

import os
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values

import storage

ENV_FILE = Path(__file__).parent.parent / ".env"


@pytest.fixture
def database_url():
    # dotenv_values only reads the file; it doesn't change os.environ,
    # so the real DATABASE_URL can't sneak into the tests.
    settings = {**dotenv_values(ENV_FILE), **os.environ}
    test_url = settings.get("TEST_DATABASE_URL")
    if not test_url:
        pytest.fail("TEST_DATABASE_URL is not set. Copy .env.example to .env.")
    if test_url == settings.get("DATABASE_URL"):
        pytest.fail("TEST_DATABASE_URL must be different from DATABASE_URL.")

    try:
        with storage.connect(test_url) as connection:
            connection.execute("TRUNCATE expenses, settings RESTART IDENTITY")
    except psycopg.OperationalError as error:
        pytest.fail(f"Can't reach the test database. Run: docker compose up -d\n{error}")

    return test_url
