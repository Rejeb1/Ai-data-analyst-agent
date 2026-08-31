from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import httpx
import pandas as pd

from app.agent import tools
from app.agent.session_store import Session
from app.agent.tool_schemas import TOOLS
from app.config import settings

CHART_KEYWORDS = ("chart", "plot", "graph", "visuali", "histogram", "distribution")
CHART_TYPE_KEYWORDS = {
    "pie": "pie",
    "line": "line",
    "scatter": "scatter",
    "histogram": "histogram",
    "distribution": "histogram",
}

SYSTEM_PROMPT_TEMPLATE = """You are a data analyst agent. You answer questions about the \
user's data by calling tools.

Available tables:
{schema}

Guidelines:
- Use query_database for filtering/aggregating with SQL.
- Use run_python for analysis SQL can't easily do (stats, correlations, custom transforms). \
run_python has NO plotting library available (no matplotlib, no plt) and cannot render a \
chart itself — it can only compute a `result` DataFrame/value. For any chart, ALWAYS use the \
separate generate_chart tool afterward.
- generate_chart NEVER takes a sql/code parameter. It only takes a result_id from a PRIOR \
query_database or run_python call, plus chart_type/x/y. To build a chart: first call \
query_database (or run_python) to get the data and its result_id, THEN call generate_chart \
with that exact result_id. Never guess a result_id or invent extra parameters.
- Call one tool at a time and wait for its result before deciding the next step.
- If the user's request contains words like "chart", "plot", "graph", or "visualize", you \
MUST call generate_chart before giving your final answer. Getting the data with \
query_database is not enough on its own in that case.
- After you have enough information, respond with a plain-language final answer (no more \
tool calls) that directly answers the question and cites the concrete numbers you found. \
Do not just describe the data schema, and never describe a tool call in plain text instead \
of actually making it.
- If a tool call fails, read the error and try a corrected call rather than giving up.
- Only state numbers, statistics, or descriptions (e.g. "the median is X", "the data is \
skewed") that came from an actual tool result. Never invent or guess a number you have not \
computed with query_database or run_python.
"""


@dataclass
class OrchestratorResult:
    answer: str
    steps: list[dict]
    sql_used: list[str]
    last_table_result_id: str | None
    last_chart_id: str | None


def _wants_chart(user_message: str) -> bool:
    return any(kw in user_message.lower() for kw in CHART_KEYWORDS)


def _format_schema(session: Session) -> str:
    if session.data_source is None:
        return "(no data source connected)"
    lines = [f"- {t.name}({', '.join(t.columns)})" for t in session.data_source.list_tables()]
    return "\n".join(lines) if lines else "(no tables loaded)"


def _call_ollama(messages: list[dict]) -> dict:
    resp = httpx.post(
        f"{settings.ollama_host}/api/chat",
        json={"model": settings.ollama_model, "messages": messages, "tools": TOOLS, "stream": False},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


KNOWN_TOOL_NAMES = {"query_database", "run_python", "generate_chart"}


def _try_parse_text_tool_call(content: str) -> dict | None:
    """Some quantized/small models occasionally write out a tool call as plain JSON text
    in the message content instead of using Ollama's proper tool_calls field. Rather than
    silently treating that JSON as the final answer, try to recognize and execute it.
    """
    text = (content or "").strip()
    if not text:
        return None

    candidates = [text]
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidates.append(text[start:end + 1])

    for candidate in candidates:
        try:
            obj = json.loads(candidate)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(obj, dict):
            continue
        name = obj.get("name")
        args = obj.get("parameters") if isinstance(obj.get("parameters"), dict) else obj.get("arguments")
        if isinstance(name, str) and name in KNOWN_TOOL_NAMES and isinstance(args, dict):
            return {"name": name, "arguments": args}
    return None


_TOOL_CALL_ATTEMPT_RE = re.compile(r'\{\s*"name"\s*:\s*"(?:%s)"' % "|".join(KNOWN_TOOL_NAMES))


def _looks_like_failed_tool_call(text: str) -> bool:
    """True when the text is clearly an attempted tool call (right shape, wrong tool name,
    or malformed JSON that _try_parse_text_tool_call couldn't recover) rather than a genuine
    answer. Used to avoid ever showing raw JSON to the user as if it were the final answer.
    """
    return bool(_TOOL_CALL_ATTEMPT_RE.search(text or ""))


def _safe_answer(content: str | None) -> str:
    """Last-resort guard: never surface raw (possibly malformed) tool-call JSON to the user
    as if it were a real answer, even after the retry nudges have been exhausted.
    """
    text = (content or "").strip()
    if not text:
        return "I wasn't able to produce an answer."
    if _looks_like_failed_tool_call(text):
        return "I tried to run an analysis step but hit a formatting error partway through. Could you try rephrasing the question?"
    return text


def _execute_tool(session: Session, name: str, arguments: dict) -> tuple[Any, bool]:
    try:
        if name == "query_database":
            return tools.query_database(session, **arguments), False
        if name == "run_python":
            return tools.run_python(session, **arguments), False
        if name == "generate_chart":
            return tools.generate_chart(session, **arguments), False
        return {"error": f"Unknown tool '{name}'"}, True
    except tools.ToolError as exc:
        return {"error": str(exc)}, True
    except TypeError as exc:
        return {"error": f"Invalid arguments for {name}: {exc}"}, True


def _auto_generate_chart(session: Session, user_message: str, result_id: str) -> str | None:
    """Deterministic fallback for when the user asked for a chart but the model never
    actually called generate_chart (or hallucinated having done so). Picks a reasonable
    chart_type/x/y from the last tabular result itself, with no LLM involved, so it can't
    be skipped or faked the way a tool call can.
    """
    try:
        df = session.get_result(result_id)
    except KeyError:
        return None
    if df.empty or len(df.columns) < 1:
        return None

    lower_msg = user_message.lower()
    chart_type = next((v for k, v in CHART_TYPE_KEYWORDS.items() if k in lower_msg), "bar")

    numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    other_cols = [c for c in df.columns if c not in numeric_cols]

    if chart_type == "histogram":
        if not numeric_cols:
            return None
        x, y = numeric_cols[0], None
    else:
        if not numeric_cols or not (other_cols or len(df.columns) > 1):
            return None
        x = other_cols[0] if other_cols else df.columns[0]
        y = numeric_cols[0] if numeric_cols[0] != x else (numeric_cols[1] if len(numeric_cols) > 1 else None)
        if y is None:
            return None

    try:
        out = tools.generate_chart(session, result_id=result_id, chart_type=chart_type, x=x, y=y)
        return out["chart_id"]
    except tools.ToolError:
        return None


def _finish(
    session: Session,
    user_message: str,
    answer: str,
    steps,
    sql_used,
    last_table_result_id,
    last_chart_id,
    wants_chart: bool = False,
    turn_result_ids: list[str] | None = None,
) -> OrchestratorResult:
    if wants_chart and last_chart_id is None:
        # Search backward through every tabular result this turn produced, not just the
        # last one — if the model's final action was an irrelevant dead-end query, an
        # earlier result from the same turn may still be exactly what's chartable.
        for result_id in reversed(turn_result_ids or ([last_table_result_id] if last_table_result_id else [])):
            auto_chart_id = _auto_generate_chart(session, user_message, result_id)
            if auto_chart_id:
                last_chart_id = auto_chart_id
                break

    session.chat_history.append({"role": "user", "content": user_message})
    session.chat_history.append({"role": "assistant", "content": answer})
    return OrchestratorResult(
        answer=answer,
        steps=steps,
        sql_used=sql_used,
        last_table_result_id=last_table_result_id,
        last_chart_id=last_chart_id,
    )


def run_turn(session: Session, user_message: str) -> OrchestratorResult:
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(schema=_format_schema(session))
    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        *session.chat_history,
        {"role": "user", "content": user_message},
    ]

    steps: list[dict] = []
    sql_used: list[str] = []
    last_table_result_id: str | None = None
    last_chart_id: str | None = None
    turn_result_ids: list[str] = []

    wants_chart = _wants_chart(user_message)
    error_nudged = False
    chart_nudged = False
    malformed_nudged = False
    blank_retries = 0
    for _ in range(settings.max_tool_iterations):
        response = _call_ollama(messages)
        message = response["message"]
        tool_calls = message.get("tool_calls") or []

        if not tool_calls:
            parsed = _try_parse_text_tool_call(message.get("content"))
            if parsed:
                tool_calls = [{"function": parsed}]

        if not tool_calls:
            # An entirely empty response (no content, no tool call) looks like sampling
            # noise rather than a considered answer — just resample instead of giving up,
            # without polluting the transcript with an empty assistant turn.
            if not (message.get("content") or "").strip() and blank_retries < 2:
                blank_retries += 1
                continue
            # A message that looks like "{"name": "some_tool", ...}" but didn't parse is an
            # attempted tool call with malformed JSON (e.g. unescaped quotes), not a genuine
            # answer. Never show that raw JSON to the user as if it were one.
            if not malformed_nudged and _looks_like_failed_tool_call(message.get("content")):
                malformed_nudged = True
                messages.append(message)
                messages.append({
                    "role": "user",
                    "content": (
                        "That was not valid JSON and could not be executed. Call the tool "
                        "properly using the tool-calling mechanism, not as text — and keep "
                        "the code/arguments simple (avoid nested quotes)."
                    ),
                })
                continue
            # Small local models sometimes give up after a failed tool call and just
            # narrate their next step in text instead of actually calling the tool.
            # Give it one chance to actually follow through before accepting this as final.
            if steps and steps[-1]["error"] and not error_nudged:
                error_nudged = True
                messages.append(message)
                messages.append({
                    "role": "user",
                    "content": (
                        "Do not describe the tool call in words. Call the tool now, "
                        "using corrected arguments based on the error above."
                    ),
                })
                continue
            # Similarly, models sometimes fetch the data but then forget to actually
            # call generate_chart even though the user explicitly asked for one.
            if wants_chart and last_chart_id is None and last_table_result_id and not chart_nudged:
                chart_nudged = True
                messages.append(message)
                messages.append({
                    "role": "user",
                    "content": (
                        f"You have not called generate_chart yet, but the user asked for a chart. "
                        f"Call generate_chart now with result_id='{last_table_result_id}' and an "
                        f"appropriate chart_type/x/y for that data."
                    ),
                })
                continue
            answer = _safe_answer(message.get("content"))
            return _finish(session, user_message, answer, steps, sql_used, last_table_result_id, last_chart_id, wants_chart, turn_result_ids)

        messages.append(message)

        for call in tool_calls:
            fn = call["function"]
            name = fn["name"]
            raw_args = fn.get("arguments", {})
            arguments = json.loads(raw_args) if isinstance(raw_args, str) else raw_args

            result, is_error = _execute_tool(session, name, arguments)

            if name == "query_database" and not is_error:
                sql_used.append(arguments.get("sql", ""))
                last_table_result_id = result.get("result_id", last_table_result_id)
                turn_result_ids.append(last_table_result_id)
            if name == "run_python" and not is_error and result.get("result_kind") == "dataframe":
                last_table_result_id = result.get("result_id", last_table_result_id)
                turn_result_ids.append(last_table_result_id)
            if name == "generate_chart" and not is_error:
                last_chart_id = result.get("chart_id", last_chart_id)

            steps.append({
                "tool": name,
                "input": arguments,
                "output_preview": json.dumps(result, default=str)[:800],
                "error": is_error,
            })

            messages.append({"role": "tool", "content": json.dumps(result, default=str)})

    messages.append({
        "role": "user",
        "content": "Please give your final answer now based on what you've found so far, without calling any more tools.",
    })
    response = _call_ollama(messages)
    content = (response["message"].get("content") or "").strip()
    answer = _safe_answer(content) if content else "I ran out of steps before finding a full answer."
    return _finish(session, user_message, answer, steps, sql_used, last_table_result_id, last_chart_id, wants_chart, turn_result_ids)
