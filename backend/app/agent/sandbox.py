from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import settings

WORKER_PATH = Path(__file__).parent / "sandbox_worker.py"


class SandboxError(Exception):
    pass


def run_python(code: str, tables: dict[str, pd.DataFrame]) -> tuple[str, Any]:
    """Executes `code` in a subprocess against `tables` (name -> DataFrame).

    Returns (result_kind, result) where result_kind is "dataframe", "scalar",
    or "none", and result is the corresponding pd.DataFrame / JSON-safe value / None.
    Raises SandboxError on failure, crash, or timeout.
    """
    with tempfile.TemporaryDirectory(prefix="agent_sandbox_") as tmpdir:
        tmp = Path(tmpdir)
        table_paths: dict[str, str] = {}
        for name, df in tables.items():
            path = tmp / f"{name}.parquet"
            df.to_parquet(path)
            table_paths[name] = str(path)

        input_path = tmp / "input.json"
        output_path = tmp / "output.json"
        input_path.write_text(json.dumps({"code": code, "tables": table_paths}), encoding="utf-8")

        try:
            proc = subprocess.run(
                [sys.executable, str(WORKER_PATH), str(input_path), str(output_path)],
                capture_output=True,
                text=True,
                timeout=settings.python_exec_timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise SandboxError(
                f"Code execution timed out after {settings.python_exec_timeout_seconds}s"
            ) from exc

        if not output_path.exists():
            raise SandboxError(f"Sandbox crashed with no output. stderr: {proc.stderr[-2000:]}")

        output = json.loads(output_path.read_text(encoding="utf-8"))

        if not output.get("ok"):
            raise SandboxError(output.get("error", "unknown sandbox error"))

        kind = output["result_kind"]
        if kind == "none":
            return kind, None
        if kind == "scalar":
            return kind, output["result_value"]
        if kind == "dataframe":
            df = pd.read_parquet(output["result_path"])
            return kind, df
        raise SandboxError(f"Unexpected result kind '{kind}'")
