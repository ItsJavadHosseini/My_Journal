"""Health, documentation, and database/migration integrity tests."""

from __future__ import annotations

import sqlite3
from typing import Any

from tests.conftest import API_PREFIX, PROJECT_ROOT, TEST_DB_PATH


def test_health_endpoint_reports_ok(client: Any) -> None:
    response = client.get(f"{API_PREFIX}/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"


def test_health_endpoint_is_also_available_at_root(client: Any) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_openapi_documentation_is_available(client: Any) -> None:
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_error_responses_use_the_documented_shape(client: Any) -> None:
    response = client.get(f"{API_PREFIX}/trades/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert isinstance(error["message"], str)
    assert "Traceback" not in error["message"]


def test_validation_errors_are_structured(client: Any) -> None:
    response = client.post(f"{API_PREFIX}/accounts", json={"name": ""})
    assert response.status_code == 422
    payload = response.json()["error"]
    assert payload["code"] == "validation_error"
    assert payload["details"]["errors"]


def test_unknown_route_returns_error_shape(client: Any) -> None:
    response = client.get(f"{API_PREFIX}/does-not-exist")
    assert response.status_code == 404
    assert "error" in response.json()


def test_migrated_schema_matches_orm_metadata() -> None:
    """The migrated database must expose every table, column, and index
    declared by the ORM, so the two can never silently drift apart."""
    from trading_journal.models import Base

    connection = sqlite3.connect(TEST_DB_PATH)
    try:
        db_tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        metadata_tables = set(Base.metadata.tables)
        missing = metadata_tables - db_tables
        assert not missing, f"tables missing from database: {missing}"

        for table_name, table in Base.metadata.tables.items():
            db_columns = {
                row[1]
                for row in connection.execute(
                    f"PRAGMA table_info({table_name})"
                )
            }
            metadata_columns = {column.name for column in table.columns}
            assert metadata_columns <= db_columns, (
                f"{table_name}: missing columns "
                f"{metadata_columns - db_columns}"
            )

        db_indexes = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            )
        }
        metadata_indexes: set[str] = set()
        for table in Base.metadata.tables.values():
            metadata_indexes.update(index.name for index in table.indexes)
        missing_indexes = metadata_indexes - db_indexes
        assert not missing_indexes, (
            f"indexes missing from database: {missing_indexes}"
        )
    finally:
        connection.close()
