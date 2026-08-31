from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.db.connection import DataSource


@dataclass
class Session:
    session_id: str
    data_source: DataSource | None = None
    chat_history: list[dict[str, Any]] = field(default_factory=list)
    results: dict[str, pd.DataFrame] = field(default_factory=dict)
    charts: dict[str, dict] = field(default_factory=dict)
    _result_counter: int = 0

    def store_result(self, df: pd.DataFrame) -> str:
        self._result_counter += 1
        result_id = f"r{self._result_counter}"
        self.results[result_id] = df
        return result_id

    def get_result(self, result_id: str) -> pd.DataFrame:
        if result_id not in self.results:
            raise KeyError(f"Unknown result_id '{result_id}'. It may have expired or never existed.")
        return self.results[result_id]


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create(self) -> Session:
        session_id = str(uuid.uuid4())
        session = Session(session_id=session_id)
        self._sessions[session_id] = session
        return session

    def get(self, session_id: str) -> Session:
        if session_id not in self._sessions:
            raise KeyError(f"Unknown session_id '{session_id}'")
        return self._sessions[session_id]


session_store = SessionStore()
