import pandas as pd
import pytest

from app.agent import sandbox


def test_run_python_dataframe_result():
    df = pd.DataFrame({"a": [1, 2, 3], "b": [10, 20, 30]})
    kind, result = sandbox.run_python("result = df.assign(c=df['a'] + df['b'])", {"df": df})
    assert kind == "dataframe"
    assert list(result["c"]) == [11, 22, 33]


def test_run_python_scalar_result():
    df = pd.DataFrame({"a": [1, 2, 3]})
    kind, result = sandbox.run_python("result = int(df['a'].sum())", {"df": df})
    assert kind == "scalar"
    assert result == 6


def test_run_python_no_result_variable():
    df = pd.DataFrame({"a": [1]})
    kind, result = sandbox.run_python("x = 1", {"df": df})
    assert kind == "none"
    assert result is None


def test_run_python_blocks_disallowed_imports():
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(sandbox.SandboxError):
        sandbox.run_python("import os\nresult = os.getcwd()", {"df": df})


def test_run_python_syntax_error_is_reported():
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(sandbox.SandboxError):
        sandbox.run_python("this is not python", {"df": df})


def test_run_python_multiple_tables():
    a = pd.DataFrame({"x": [1, 2]})
    b = pd.DataFrame({"x": [3, 4]})
    kind, result = sandbox.run_python(
        "result = int(tables['a']['x'].sum() + tables['b']['x'].sum())", {"a": a, "b": b}
    )
    assert kind == "scalar"
    assert result == 10
