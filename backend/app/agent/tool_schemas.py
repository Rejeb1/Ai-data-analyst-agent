TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "query_database",
            "description": (
                "Run a read-only SQL SELECT query against the connected data source and "
                "get back the matching rows. Use this first to explore or filter data."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {"type": "string", "description": "A SQL SELECT statement."},
                },
                "required": ["sql"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": (
                "Run pandas/numpy Python code for analysis that SQL can't easily express "
                "(stats, groupby transforms, correlations, etc). The loaded tables are "
                "available as `df` (if there's exactly one) or `tables['name']`. If you were "
                "given input_result_id, that prior result is available as `df` instead. Set a "
                "variable named `result` to a DataFrame or a JSON-safe scalar/dict; that is what "
                "gets returned."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Python code. Must set a `result` variable."},
                    "input_result_id": {
                        "type": "string",
                        "description": "Optional result_id from a prior query_database/run_python call to use as `df`.",
                    },
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_chart",
            "description": (
                "Build a chart from a prior query_database/run_python result (referenced by result_id). "
                "Choose chart_type from: bar, line, scatter, pie, histogram."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "result_id": {"type": "string", "description": "A result_id returned by a prior tool call."},
                    "chart_type": {"type": "string", "enum": ["bar", "line", "scatter", "pie", "histogram"]},
                    "x": {"type": "string", "description": "Column name for the x-axis (or pie labels)."},
                    "y": {"type": "string", "description": "Column name for the y-axis (or pie values). Not needed for histogram."},
                    "color": {"type": "string", "description": "Optional column name to color/group by."},
                    "title": {"type": "string", "description": "Optional chart title."},
                },
                "required": ["result_id", "chart_type", "x"],
            },
        },
    },
]
