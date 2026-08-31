from typing import Any, Literal

from pydantic import BaseModel


class SessionCreateResponse(BaseModel):
    session_id: str


class TableSchema(BaseModel):
    name: str
    columns: list[str]


class DataSourceResponse(BaseModel):
    engine_kind: Literal["duckdb", "sqlalchemy"]
    tables: list[TableSchema]


class ConnectRequest(BaseModel):
    dialect: Literal["sqlite", "postgres"]
    # sqlite: path to a .db/.sqlite file. postgres: a SQLAlchemy-style URL
    # (postgresql://user:pass@host:port/dbname) or the individual fields below.
    path_or_url: str | None = None
    host: str | None = None
    port: int | None = None
    database: str | None = None
    username: str | None = None
    password: str | None = None


class ChatRequest(BaseModel):
    message: str


class ToolStep(BaseModel):
    tool: str
    input: dict[str, Any]
    output_preview: str
    error: bool = False


class TablePreview(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    truncated: bool


class ChatResponse(BaseModel):
    answer: str
    steps: list[ToolStep]
    sql_used: list[str]
    table: TablePreview | None = None
    chart: dict[str, Any] | None = None
