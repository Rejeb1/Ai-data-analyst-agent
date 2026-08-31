from __future__ import annotations

import re

from app.db.connection import DataSource


def sanitize_table_name(filename: str) -> str:
    stem = filename.rsplit(".", 1)[0]
    name = re.sub(r"[^a-zA-Z0-9_]", "_", stem).strip("_").lower()
    if not name or not name[0].isalpha():
        name = f"t_{name}"
    return name


def load_csv(ds: DataSource, csv_path: str, table_name: str) -> None:
    if ds.engine_kind != "duckdb":
        raise ValueError("CSV upload requires a duckdb-backed DataSource")
    assert ds.duckdb_conn is not None
    ds.duckdb_conn.execute(
        f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM read_csv_auto(?)",
        [csv_path],
    )
    if table_name not in ds.registered_tables:
        ds.registered_tables.append(table_name)
