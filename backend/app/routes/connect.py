from fastapi import APIRouter, HTTPException

from app.agent.session_store import session_store
from app.db.connection import postgres_datasource, sqlite_datasource
from app.models.schemas import ConnectRequest, DataSourceResponse

router = APIRouter(prefix="/sessions", tags=["connect"])


def _build_postgres_url(req: ConnectRequest) -> str:
    if req.path_or_url:
        return req.path_or_url
    if not all([req.host, req.database, req.username]):
        raise HTTPException(
            status_code=400,
            detail="Provide either path_or_url or host/database/username for a postgres connection.",
        )
    port = req.port or 5432
    auth = req.username
    if req.password:
        auth += f":{req.password}"
    return f"postgresql+psycopg2://{auth}@{req.host}:{port}/{req.database}"


@router.post("/{session_id}/connect", response_model=DataSourceResponse)
def connect_database(session_id: str, req: ConnectRequest) -> DataSourceResponse:
    try:
        session = session_store.get(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        if req.dialect == "sqlite":
            if not req.path_or_url:
                raise HTTPException(status_code=400, detail="path_or_url (path to the .db/.sqlite file) is required.")
            session.data_source = sqlite_datasource(req.path_or_url)
        else:
            url = _build_postgres_url(req)
            session.data_source = postgres_datasource(url)

        tables = session.data_source.list_tables()
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Failed to connect: {exc}") from exc

    return DataSourceResponse(engine_kind=session.data_source.engine_kind, tables=tables)
