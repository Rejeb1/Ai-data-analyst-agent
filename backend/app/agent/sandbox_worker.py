"""Standalone worker executed in a subprocess to run untrusted analysis code.

Deliberately has no dependency on the rest of the `app` package (it is invoked
as a plain script via `python sandbox_worker.py <input.json> <output.json>`),
and restricts builtins/imports so the agent's generated code can only touch
pandas/numpy-style data analysis, not the filesystem, network, or process.
"""

from __future__ import annotations

import json
import sys

ALLOWED_MODULES = {
    "pandas",
    "numpy",
    "math",
    "statistics",
    "datetime",
    "re",
    "itertools",
    "collections",
}

SAFE_BUILTIN_NAMES = [
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "int", "len", "list", "map", "max", "min", "print", "range", "round",
    "set", "sorted", "str", "sum", "tuple", "zip", "True", "False", "None",
    "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
    "StopIteration", "isinstance", "type",
]


def _restricted_import(name, globals=None, locals=None, fromlist=(), level=0):
    root = name.split(".")[0]
    if root not in ALLOWED_MODULES:
        raise ImportError(f"import of '{name}' is not allowed in the sandbox")
    return __import__(name, globals, locals, fromlist, level)


def run(code: str, tables: dict) -> dict:
    import pandas as pd
    import numpy as np

    safe_builtins = {n: __builtins__[n] if isinstance(__builtins__, dict) else getattr(__builtins__, n)
                     for n in SAFE_BUILTIN_NAMES}
    safe_builtins["__import__"] = _restricted_import

    exec_globals = {"__builtins__": safe_builtins, "pd": pd, "np": np, "tables": tables}
    if len(tables) == 1:
        exec_globals["df"] = next(iter(tables.values()))
    exec_locals: dict = {}

    exec(compile(code, "<agent_code>", "exec"), exec_globals, exec_locals)

    result = exec_locals.get("result", exec_globals.get("result"))
    return {"result": result}


def main() -> None:
    input_path, output_path = sys.argv[1], sys.argv[2]

    with open(input_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    code = payload["code"]
    table_paths: dict[str, str] = payload["tables"]

    output: dict = {"ok": False}
    try:
        import pandas as pd

        tables = {name: pd.read_parquet(path) for name, path in table_paths.items()}
        outcome = run(code, tables)
        result = outcome["result"]

        if result is None:
            output = {"ok": True, "result_kind": "none"}
        elif isinstance(result, pd.DataFrame):
            result_path = output_path + ".result.parquet"
            result.to_parquet(result_path)
            output = {"ok": True, "result_kind": "dataframe", "result_path": result_path}
        else:
            try:
                json.dumps(result)
                output = {"ok": True, "result_kind": "scalar", "result_value": result}
            except TypeError:
                output = {"ok": True, "result_kind": "scalar", "result_value": str(result)}
    except Exception as exc:  # noqa: BLE001 - reported back to the agent as a tool error
        output = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f)


if __name__ == "__main__":
    main()
