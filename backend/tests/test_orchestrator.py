import pandas as pd
import pytest

from app.agent import orchestrator
from app.agent.session_store import Session
from app.db.connection import new_duckdb_datasource


@pytest.mark.parametrize("message", [
    "show me a bar chart of revenue by region",
    "plot revenue over time",
    "show a graph of revenue",
    "can you visualize the data",
    "show me a histogram of order revenue",
    "what's the distribution of order revenue",
])
def test_wants_chart_true_for_chart_requests(message):
    assert orchestrator._wants_chart(message) is True


@pytest.mark.parametrize("message", [
    "what is the total revenue",
    "how many rows are there",
    "what's the average order value",
])
def test_wants_chart_false_for_non_chart_requests(message):
    assert orchestrator._wants_chart(message) is False


def test_try_parse_text_tool_call_recognizes_bare_json():
    text = '{"name":"generate_chart","parameters":{"chart_type":"bar","x":"region","y":"revenue","result_id":"r1"}}'
    parsed = orchestrator._try_parse_text_tool_call(text)
    assert parsed == {
        "name": "generate_chart",
        "arguments": {"chart_type": "bar", "x": "region", "y": "revenue", "result_id": "r1"},
    }


def test_try_parse_text_tool_call_recognizes_arguments_key():
    text = '{"name":"query_database","arguments":{"sql":"SELECT 1"}}'
    parsed = orchestrator._try_parse_text_tool_call(text)
    assert parsed == {"name": "query_database", "arguments": {"sql": "SELECT 1"}}


def test_try_parse_text_tool_call_handles_surrounding_prose():
    text = 'Sure, I will call this:\n{"name":"query_database","parameters":{"sql":"SELECT 1"}}\nThanks.'
    parsed = orchestrator._try_parse_text_tool_call(text)
    assert parsed == {"name": "query_database", "arguments": {"sql": "SELECT 1"}}


def test_try_parse_text_tool_call_rejects_malformed_json_with_unescaped_quotes():
    # Reproduces the real failure: the model writes unescaped inner quotes inside the
    # "code" string, breaking JSON syntax. json.loads can't recover from this, so this
    # must return None (handled instead by _looks_like_failed_tool_call downstream).
    text = '{"name":"run_python","parameters": {"code": "df = pd.DataFrame({"date": "x"})"}}'
    assert orchestrator._try_parse_text_tool_call(text) is None


def test_looks_like_failed_tool_call_true_for_malformed_attempt():
    text = '{"name":"run_python","parameters": {"code": "df = pd.DataFrame({"date": "x"})"}}'
    assert orchestrator._looks_like_failed_tool_call(text) is True


def test_looks_like_failed_tool_call_false_for_plain_prose():
    assert orchestrator._looks_like_failed_tool_call("The total revenue is $1,000.") is False


def test_safe_answer_replaces_failed_tool_call_json():
    text = '{"name":"generate_chart","parameters": {"x": "region"'  # truncated/malformed
    assert orchestrator._safe_answer(text) == (
        "I tried to run an analysis step but hit a formatting error partway through. "
        "Could you try rephrasing the question?"
    )


def test_safe_answer_passes_through_real_answer():
    assert orchestrator._safe_answer("Total revenue is $1,000.") == "Total revenue is $1,000."


def test_safe_answer_handles_empty_content():
    assert orchestrator._safe_answer(None) == "I wasn't able to produce an answer."
    assert orchestrator._safe_answer("") == "I wasn't able to produce an answer."


def test_try_parse_text_tool_call_rejects_plain_prose():
    assert orchestrator._try_parse_text_tool_call("The total revenue is $1,000.") is None


def test_try_parse_text_tool_call_rejects_unknown_tool_name():
    text = '{"name":"delete_everything","parameters":{}}'
    assert orchestrator._try_parse_text_tool_call(text) is None


def test_try_parse_text_tool_call_handles_empty_content():
    assert orchestrator._try_parse_text_tool_call(None) is None
    assert orchestrator._try_parse_text_tool_call("") is None


@pytest.fixture
def session() -> Session:
    return Session(session_id="test", data_source=new_duckdb_datasource())


def test_auto_generate_chart_default_bar(session):
    df = pd.DataFrame({"region": ["North", "South"], "revenue": [100, 200]})
    result_id = session.store_result(df)

    chart_id = orchestrator._auto_generate_chart(session, "show me a bar chart of revenue by region", result_id)

    assert chart_id is not None
    assert session.charts[chart_id]["data"][0]["type"] == "bar"


def test_auto_generate_chart_picks_type_from_keyword(session):
    df = pd.DataFrame({"region": ["North", "South"], "revenue": [100, 200]})
    result_id = session.store_result(df)

    chart_id = orchestrator._auto_generate_chart(session, "plot a pie chart of revenue by region", result_id)

    assert chart_id is not None
    assert session.charts[chart_id]["data"][0]["type"] == "pie"


def test_auto_generate_chart_histogram_needs_only_numeric(session):
    df = pd.DataFrame({"revenue": [100, 200, 150]})
    result_id = session.store_result(df)

    chart_id = orchestrator._auto_generate_chart(session, "show the distribution of revenue", result_id)

    assert chart_id is not None
    assert session.charts[chart_id]["data"][0]["type"] == "histogram"


def test_auto_generate_chart_returns_none_without_numeric_column(session):
    df = pd.DataFrame({"region": ["North", "South"]})
    result_id = session.store_result(df)

    chart_id = orchestrator._auto_generate_chart(session, "show me a chart of region", result_id)

    assert chart_id is None


def test_auto_generate_chart_returns_none_for_unknown_result_id(session):
    chart_id = orchestrator._auto_generate_chart(session, "show me a chart", "does_not_exist")
    assert chart_id is None


def test_finish_fills_in_chart_when_missing_and_requested(session):
    df = pd.DataFrame({"region": ["North", "South"], "revenue": [100, 200]})
    result_id = session.store_result(df)

    result = orchestrator._finish(
        session,
        user_message="show me a bar chart of revenue by region",
        answer="Here you go.",
        steps=[],
        sql_used=[],
        last_table_result_id=result_id,
        last_chart_id=None,
        wants_chart=True,
    )

    assert result.last_chart_id is not None
    assert result.last_chart_id in session.charts


def test_finish_leaves_chart_none_when_not_requested(session):
    df = pd.DataFrame({"region": ["North", "South"], "revenue": [100, 200]})
    result_id = session.store_result(df)

    result = orchestrator._finish(
        session,
        user_message="what is the total revenue",
        answer="1234",
        steps=[],
        sql_used=[],
        last_table_result_id=result_id,
        last_chart_id=None,
        wants_chart=False,
    )

    assert result.last_chart_id is None


def test_run_turn_retries_on_blank_response_then_succeeds(session, monkeypatch):
    # Reproduces the real failure: after an error-correction nudge, the model sometimes
    # comes back with a genuinely empty message (no content, no tool call) rather than
    # narrating or retrying — that should be resampled, not accepted as "no answer".
    responses = [
        {"message": {"role": "assistant", "content": "", "tool_calls": []}},
        {"message": {"role": "assistant", "content": "   ", "tool_calls": []}},
        {"message": {"role": "assistant", "content": "The answer is 42.", "tool_calls": []}},
    ]
    calls = {"n": 0}

    def fake_call_ollama(messages):
        resp = responses[calls["n"]]
        calls["n"] += 1
        return resp

    monkeypatch.setattr(orchestrator, "_call_ollama", fake_call_ollama)

    result = orchestrator.run_turn(session, "what is the answer?")

    assert result.answer == "The answer is 42."
    assert calls["n"] == 3


def test_run_turn_gives_up_after_repeated_blank_responses(session, monkeypatch):
    monkeypatch.setattr(
        orchestrator, "_call_ollama",
        lambda messages: {"message": {"role": "assistant", "content": "", "tool_calls": []}},
    )

    result = orchestrator.run_turn(session, "what is the answer?")

    assert result.answer == "I wasn't able to produce an answer."


def test_finish_falls_back_to_earlier_turn_result_when_last_is_unchartable(session):
    # Reproduces the real failure: the model's final query was an irrelevant single-column
    # dead-end (e.g. SELECT order_id ... LIMIT 1), but an earlier result from the same turn
    # (region/revenue) is exactly what should be charted instead of giving up.
    good_result_id = session.store_result(pd.DataFrame({"region": ["North", "South"], "revenue": [100, 200]}))
    dead_end_result_id = session.store_result(pd.DataFrame({"order_id": [20]}))

    result = orchestrator._finish(
        session,
        user_message="plot revenue by region as a bar chart",
        answer="I ran out of steps before finding a full answer.",
        steps=[],
        sql_used=[],
        last_table_result_id=dead_end_result_id,
        last_chart_id=None,
        wants_chart=True,
        turn_result_ids=[good_result_id, dead_end_result_id],
    )

    assert result.last_chart_id is not None
    chart = session.charts[result.last_chart_id]
    assert chart["data"][0]["x"] == ["North", "South"]
