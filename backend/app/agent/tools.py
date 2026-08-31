from __future__ import annotations

import json
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.io as pio

from app.agent import sandbox
from app.agent.session_store import Session
from app.config import settings
from app.db.connection import DataSourceError

CHART_BUILDERS = {
    "bar": lambda df, x, y, color, title: px.bar(df, x=x, y=y, color=color, title=title),
    "line": lambda df, x, y, color, title: px.line(df, x=x, y=y, color=color, title=title),
    "scatter": lambda df, x, y, color, title: px.scatter(df, x=x, y=y, color=color, title=title),
    "pie": lambda df, x, y, color, title: px.pie(df, names=x, values=y, title=title),
    "histogram": lambda df, x, y, color, title: px.histogram(df, x=x, color=color, title=title),
}


class ToolError(Exception):
    pass


def _dataframe_preview_text(df: pd.DataFrame, max_rows: int = 15) -> str:
    if df.empty:
        return "(0 rows)"
    head = df.head(max_rows)
    text = head.to_csv(index=False)
    suffix = f"\n... ({len(df) - max_rows} more rows)" if len(df) > max_rows else ""
    return text + suffix


def query_database(session: Session, sql: str) -> dict[str, Any]:
    if session.data_source is None:
        raise ToolError("No data source is connected yet.")
    try:
        columns, rows = session.data_source.execute_sql(sql)
    except DataSourceError as exc:
        raise ToolError(f"SQL error: {exc}") from exc

    df = pd.DataFrame(rows, columns=columns)
    result_id = session.store_result(df)
    return {
        "result_id": result_id,
        "columns": columns,
        "row_count": len(df),
        "preview_text": _dataframe_preview_text(df),
    }


def run_python(session: Session, code: str, input_result_id: str | None = None) -> dict[str, Any]:
    if session.data_source is None:
        raise ToolError("No data source is connected yet.")

    if input_result_id:
        try:
            tables = {"df": session.get_result(input_result_id)}
        except KeyError as exc:
            raise ToolError(str(exc)) from exc
    else:
        tables = {}
        for t in session.data_source.list_tables():
            tables[t.name] = session.data_source.dataframe(f"SELECT * FROM {t.name}")

    try:
        kind, result = sandbox.run_python(code, tables)
    except sandbox.SandboxError as exc:
        raise ToolError(str(exc)) from exc

    if kind == "none":
        return {"result_kind": "none", "message": "Code ran but did not set a `result` variable."}
    if kind == "scalar":
        return {"result_kind": "scalar", "value": result}

    result_id = session.store_result(result)
    return {
        "result_kind": "dataframe",
        "result_id": result_id,
        "columns": list(result.columns),
        "row_count": len(result),
        "preview_text": _dataframe_preview_text(result),
    }


def generate_chart(
    session: Session,
    result_id: str,
    chart_type: str,
    x: str,
    y: str | None = None,
    color: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    if chart_type not in CHART_BUILDERS:
        raise ToolError(f"Unknown chart_type '{chart_type}'. Choose one of: {list(CHART_BUILDERS)}")
    try:
        df = session.get_result(result_id)
    except KeyError as exc:
        raise ToolError(str(exc)) from exc

    for col in [c for c in (x, y, color) if c]:
        if col not in df.columns:
            raise ToolError(f"Column '{col}' not found in result '{result_id}'. Columns: {list(df.columns)}")

    try:
        fig = CHART_BUILDERS[chart_type](df, x, y, color, title)
    except Exception as exc:  # noqa: BLE001 - surfaced back to the agent
        raise ToolError(f"Failed to build chart: {exc}") from exc

    chart_id = f"c{len(session.charts) + 1}"
    chart_json = json.loads(pio.to_json(fig))
    session.charts[chart_id] = chart_json

    return {"chart_id": chart_id, "chart_type": chart_type, "message": "Chart generated."}
