# AI Data Analyst Agent

Upload a CSV or connect to a SQLite/Postgres database, ask questions in plain English, and
get back SQL, Python analysis, and charts. A local LLM (via [Ollama](https://ollama.com))
acts as the agent orchestrator: it calls tools (`query_database`, `run_python`,
`generate_chart`), reads their results, and can retry/re-analyze on errors before giving a
final answer.

## Architecture

```
User question -> Agent orchestrator (Ollama tool-calling loop, may re-analyze)
              -> query_database | run_python | generate_chart
              -> Interpret results
              -> Answer + table + chart
```

- **Backend**: FastAPI (`backend/`). CSV uploads are loaded into an in-memory DuckDB
  connection; connecting to an existing database uses a SQLAlchemy engine (SQLite or
  Postgres). `run_python` executes agent-generated code in a sandboxed subprocess
  (whitelisted imports, timeout). `generate_chart` builds a Plotly figure server-side from a
  declarative spec (chart_type/x/y) rather than free-form plotting code.
- **Frontend**: React + TypeScript (`frontend/`), not yet scaffolded — see below.
- **LLM**: local, via Ollama (`llama3.2:3b` by default). No API key needed.

## Backend setup

```bash
cd backend
python -m venv venv
./venv/Scripts/activate   # Windows
pip install -r requirements.txt
```

Make sure Ollama is running and the model is pulled:

```bash
ollama pull llama3.2:3b
```

Run the server:

```bash
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000/docs` for the interactive API (create a session, upload
`sample_data/sales.csv`, then POST a chat message).

Run tests:

```bash
pytest
```

### API

- `POST /sessions` -> `{session_id}`
- `POST /sessions/{id}/upload` -> multipart CSV upload
- `POST /sessions/{id}/connect` -> `{dialect: "sqlite"|"postgres", path_or_url, ...}`
- `POST /sessions/{id}/chat` -> `{message}` -> `{answer, steps, sql_used, table, chart}`

## Frontend setup (requires Node.js)

Not yet scaffolded. Once Node.js/npm are installed:

```bash
cd frontend
npm create vite@latest . -- --template react-ts
npm install axios react-plotly.js plotly.js-dist-min
npm run dev
```

It talks to the backend at `http://127.0.0.1:8000` (CORS is already configured for the Vite
dev server on `http://localhost:5173`).

## Known limitations

- `llama3.2:3b` is small, and it noticeably struggles with multi-step tool chains — in manual
  testing it reliably gets simple lookups right, but on "make me a chart" requests it
  sometimes calls `generate_chart` with a made-up `result_id` instead of chaining from a
  prior `query_database` call, or fetches the right data and then just answers in text
  without ever calling `generate_chart` (occasionally even writing the raw tool-call JSON
  as plain text instead of using Ollama's actual tool-calling field, or claiming a chart is
  "shown" when none was made). The orchestrator (`agent/orchestrator.py`) mitigates this with
  three layers: it detects and executes a tool call that was written as text JSON instead of
  a proper tool_calls entry, retries once when a real tool call errors, and — as a last
  resort with no LLM involved — deterministically builds a chart itself from the last table
  result if the user clearly asked for one and the model never produced it. Together these
  make chart requests reliable in practice, though occasional model flakiness (e.g. skipping
  tool calls entirely on a given turn) can still happen. Swapping `OLLAMA_MODEL` in `.env`
  for a larger tool-calling-capable model (e.g. `qwen2.5:7b`, `llama3.1:8b`) reduces this
  further if you have the hardware for it.
- Ollama's own CUDA backend can occasionally crash on tool-calling requests with `CUDA
  error: an illegal memory access` (a known, unresolved upstream bug — see
  [ollama/ollama#15863](https://github.com/ollama/ollama/issues/15863)), especially on
  lower-VRAM GPUs. This is not a bug in this project's code; Ollama automatically reloads
  the model and recovers on the next request, and this backend surfaces the failure as a
  clean error instead of corrupting session state.
- The Python sandbox restricts imports and runs with a timeout, but is not hardened for
  untrusted multi-tenant use — it's appropriate for a local, single-user tool.
