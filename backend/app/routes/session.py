from fastapi import APIRouter

from app.agent.session_store import session_store
from app.models.schemas import SessionCreateResponse

router = APIRouter(prefix="/sessions", tags=["session"])


@router.post("", response_model=SessionCreateResponse)
def create_session() -> SessionCreateResponse:
    session = session_store.create()
    return SessionCreateResponse(session_id=session.session_id)
