from pathlib import Path

import pytest

from app.agent import tools
from app.agent.session_store import Session
from app.db.connection import new_duckdb_datasource
from app.db.loader import load_csv

SAMPLE_CSV = Path(__file__).parent.parent / "sample_data" / "sales.csv"


@pytest.fixture
def session() -> Session:
    ds = new_duckdb_datasource()
    load_csv(ds, str(SAMPLE_CSV), "sales")
    return Session(session_id="test", data_source=ds)


def test_query_database_returns_rows(session):
    out = tools.query_database(session, "SELECT region, SUM(revenue) AS total FROM sales GROUP BY region")
    assert out["row_count"] == 4
    assert "result_id" in out
    df = session.get_result(out["result_id"])
    assert set(df["region"]) == {"East", "West", "South", "North"}


def test_query_database_bad_sql_raises_tool_error(session):
    with pytest.raises(tools.ToolError):
        tools.query_database(session, "SELECT * FROM not_a_table")


def test_run_python_over_loaded_tables(session):
    out = tools.run_python(session, "result = int(df['quantity'].sum())")
    assert out["result_kind"] == "scalar"
    assert out["value"] == sum([3, 10, 1, 2, 1, 5, 2, 15, 4, 6, 3, 2, 8, 20, 5, 3, 2, 7, 12, 3])


def test_run_python_chained_from_query_result(session):
    q = tools.query_database(session, "SELECT * FROM sales WHERE region = 'East'")
    out = tools.run_python(session, "result = int(df['revenue'].sum())", input_result_id=q["result_id"])
    assert out["result_kind"] == "scalar"
    assert out["value"] == 75 + 180 + 125 + 540 + 225 + 114


def test_generate_chart_from_query_result(session):
    q = tools.query_database(session, "SELECT region, SUM(revenue) AS total FROM sales GROUP BY region")
    out = tools.generate_chart(session, result_id=q["result_id"], chart_type="bar", x="region", y="total")
    assert out["chart_id"] in session.charts
    assert session.charts[out["chart_id"]]["data"][0]["type"] == "bar"


def test_generate_chart_unknown_column_raises(session):
    q = tools.query_database(session, "SELECT region, SUM(revenue) AS total FROM sales GROUP BY region")
    with pytest.raises(tools.ToolError):
        tools.generate_chart(session, result_id=q["result_id"], chart_type="bar", x="not_a_column", y="total")
