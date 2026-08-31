from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import duckdb
import pandas as pd
from sqlalchemy import Engine, create_engine, inspect, text

from app.models.schemas import TableSchema


class DataSourceError(Exception):
    pass


@dataclass
class DataSource:
    """Wraps whichever query engine is active for a session.

    CSV uploads live in an in-memory DuckDB connection. Connecting to an
    existing SQLite/Postgres database uses a SQLAlchemy engine instead. Both
    are exposed through the same execute_sql / list_tables / dataframe API so
    the agent tools don't need to know which one is active.
    """

    engine_kind: Literal["duckdb", "sqlalchemy"]
    duckdb_conn: duckdb.DuckDBPyConnection | None = None
    sqlalchemy_engine: Engine | None = None
    registered_tables: list[str] = field(default_factory=list)

    def execute_sql(self, sql: str) -> tuple[list[str], list[dict]]:
        try:
            if self.engine_kind == "duckdb":
                assert self.duckdb_conn is not None
                result = self.duckdb_conn.execute(sql)
                columns = [d[0] for d in result.description]
                rows = [dict(zip(columns, row)) for row in result.fetchall()]
            else:
                assert self.sqlalchemy_engine is not None
                with self.sqlalchemy_engine.connect() as conn:
                    result = conn.execute(text(sql))
                    columns = list(result.keys())
                    rows = [dict(row._mapping) for row in result.fetchall()]
            return columns, rows
        except Exception as exc:  # noqa: BLE001 - surfaced back to the agent as a tool error
            raise DataSourceError(str(exc)) from exc

    def dataframe(self, sql: str) -> pd.DataFrame:
        try:
            if self.engine_kind == "duckdb":
                assert self.duckdb_conn is not None
                return self.duckdb_conn.execute(sql).fetchdf()
            assert self.sqlalchemy_engine is not None
            with self.sqlalchemy_engine.connect() as conn:
                return pd.read_sql(text(sql), conn)
        except Exception as exc:  # noqa: BLE001
            raise DataSourceError(str(exc)) from exc

    def list_tables(self) -> list[TableSchema]:
        if self.engine_kind == "duckdb":
            assert self.duckdb_conn is not None
            schemas = []
            for name in self.registered_tables:
                cols = self.duckdb_conn.execute(f"DESCRIBE {name}").fetchall()
                schemas.append(TableSchema(name=name, columns=[c[0] for c in cols]))
            return schemas

        assert self.sqlalchemy_engine is not None
        inspector = inspect(self.sqlalchemy_engine)
        schemas = []
        for name in inspector.get_table_names():
            cols = inspector.get_columns(name)
            schemas.append(TableSchema(name=name, columns=[c["name"] for c in cols]))
        return schemas


def new_duckdb_datasource() -> DataSource:
    return DataSource(engine_kind="duckdb", duckdb_conn=duckdb.connect(database=":memory:"))


def sqlite_datasource(path: str) -> DataSource:
    engine = create_engine(f"sqlite:///{path}")
    return DataSource(engine_kind="sqlalchemy", sqlalchemy_engine=engine)


def postgres_datasource(url: str) -> DataSource:
    engine = create_engine(url)
    return DataSource(engine_kind="sqlalchemy", sqlalchemy_engine=engine)
