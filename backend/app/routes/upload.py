from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from app.agent.session_store import session_store
from app.config import settings
from app.db.connection import new_duckdb_datasource
from app.db.loader import load_csv, sanitize_table_name
from app.models.schemas import DataSourceResponse

router = APIRouter(prefix="/sessions", tags=["upload"])

UPLOAD_DIR = Path(settings.upload_dir)


@router.post("/{session_id}/upload", response_model=DataSourceResponse)
async def upload_csv(session_id: str, file: UploadFile) -> DataSourceResponse:
    try:
        session = session_store.get(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported for upload.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOAD_DIR / f"{session_id}_{file.filename}"
    contents = await file.read()
    dest.write_bytes(contents)

    if session.data_source is None or session.data_source.engine_kind != "duckdb":
        session.data_source = new_duckdb_datasource()

    table_name = sanitize_table_name(file.filename)
    try:
        load_csv(session.data_source, str(dest), table_name)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Failed to load CSV: {exc}") from exc

    return DataSourceResponse(engine_kind=session.data_source.engine_kind, tables=session.data_source.list_tables())
