from fastapi import APIRouter, HTTPException

from app.agent import orchestrator
from app.agent.session_store import session_store
from app.config import settings
from app.models.schemas import ChatRequest, ChatResponse, TablePreview, ToolStep

router = APIRouter(prefix="/sessions", tags=["chat"])


@router.post("/{session_id}/chat", response_model=ChatResponse)
def chat(session_id: str, req: ChatRequest) -> ChatResponse:
    try:
        session = session_store.get(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if session.data_source is None:
        raise HTTPException(status_code=400, detail="Upload a CSV or connect a database before chatting.")

    try:
        result = orchestrator.run_turn(session, req.message)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Agent failed: {exc}") from exc

    table = None
    if result.last_table_result_id:
        df = session.get_result(result.last_table_result_id)
        capped = df.head(settings.max_result_rows)
        table = TablePreview(
            columns=list(df.columns),
            rows=capped.to_dict(orient="records"),
            truncated=len(df) > settings.max_result_rows,
        )

    chart = session.charts.get(result.last_chart_id) if result.last_chart_id else None

    return ChatResponse(
        answer=result.answer,
        steps=[ToolStep(**s) for s in result.steps],
        sql_used=result.sql_used,
        table=table,
        chart=chart,
    )
