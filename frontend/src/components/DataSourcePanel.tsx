import { useRef, useState } from "react";
import type { ConnectRequest, DataSourceResponse } from "../api/types";
import { connectDatabase, extractErrorMessage, uploadCsv } from "../api/client";

interface Props {
  sessionId: string | null;
  dataSource: DataSourceResponse | null;
  onDataSourceChange: (ds: DataSourceResponse) => void;
}

type Mode = "upload" | "connect";

export function DataSourcePanel({ sessionId, dataSource, onDataSourceChange }: Props) {
  const [mode, setMode] = useState<Mode>("upload");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [dialect, setDialect] = useState<"sqlite" | "postgres">("sqlite");
  const [sqlitePath, setSqlitePath] = useState("");
  const [pgUrl, setPgUrl] = useState("");
  const [pgHost, setPgHost] = useState("localhost");
  const [pgPort, setPgPort] = useState("5432");
  const [pgDatabase, setPgDatabase] = useState("");
  const [pgUsername, setPgUsername] = useState("");
  const [pgPassword, setPgPassword] = useState("");

  async function handleUpload() {
    if (!sessionId || !fileInputRef.current?.files?.[0]) return;
    setBusy(true);
    setError(null);
    try {
      const ds = await uploadCsv(sessionId, fileInputRef.current.files[0]);
      onDataSourceChange(ds);
      fileInputRef.current.value = "";
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleConnect() {
    if (!sessionId) return;
    setBusy(true);
    setError(null);
    try {
      const req: ConnectRequest =
        dialect === "sqlite"
          ? { dialect, path_or_url: sqlitePath }
          : {
              dialect,
              path_or_url: pgUrl || undefined,
              host: pgUrl ? undefined : pgHost,
              port: pgUrl ? undefined : Number(pgPort),
              database: pgUrl ? undefined : pgDatabase,
              username: pgUrl ? undefined : pgUsername,
              password: pgUrl ? undefined : pgPassword,
            };
      const ds = await connectDatabase(sessionId, req);
      onDataSourceChange(ds);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <aside className="data-source-panel">
      <h2>Data source</h2>

      <div className="mode-toggle">
        <button className={mode === "upload" ? "active" : ""} onClick={() => setMode("upload")}>
          Upload CSV
        </button>
        <button className={mode === "connect" ? "active" : ""} onClick={() => setMode("connect")}>
          Connect DB
        </button>
      </div>

      {mode === "upload" && (
        <div className="panel-form">
          <input ref={fileInputRef} type="file" accept=".csv" />
          <button disabled={busy || !sessionId} onClick={handleUpload}>
            {busy ? "Uploading…" : "Upload"}
          </button>
        </div>
      )}

      {mode === "connect" && (
        <div className="panel-form">
          <label>
            Dialect
            <select value={dialect} onChange={(e) => setDialect(e.target.value as "sqlite" | "postgres")}>
              <option value="sqlite">SQLite</option>
              <option value="postgres">Postgres</option>
            </select>
          </label>

          {dialect === "sqlite" ? (
            <label>
              File path
              <input
                type="text"
                placeholder="C:\path\to\database.db"
                value={sqlitePath}
                onChange={(e) => setSqlitePath(e.target.value)}
              />
            </label>
          ) : (
            <>
              <label>
                Connection URL (optional, overrides fields below)
                <input
                  type="text"
                  placeholder="postgresql://user:pass@host:5432/dbname"
                  value={pgUrl}
                  onChange={(e) => setPgUrl(e.target.value)}
                />
              </label>
              <div className="field-row">
                <label>
                  Host
                  <input type="text" value={pgHost} onChange={(e) => setPgHost(e.target.value)} />
                </label>
                <label>
                  Port
                  <input type="text" value={pgPort} onChange={(e) => setPgPort(e.target.value)} />
                </label>
              </div>
              <label>
                Database
                <input type="text" value={pgDatabase} onChange={(e) => setPgDatabase(e.target.value)} />
              </label>
              <div className="field-row">
                <label>
                  Username
                  <input type="text" value={pgUsername} onChange={(e) => setPgUsername(e.target.value)} />
                </label>
                <label>
                  Password
                  <input type="password" value={pgPassword} onChange={(e) => setPgPassword(e.target.value)} />
                </label>
              </div>
            </>
          )}

          <button disabled={busy || !sessionId} onClick={handleConnect}>
            {busy ? "Connecting…" : "Connect"}
          </button>
        </div>
      )}

      {error && <div className="panel-error">{error}</div>}

      {dataSource && dataSource.tables.length > 0 && (
        <div className="schema-list">
          <h3>Loaded tables</h3>
          {dataSource.tables.map((t) => (
            <div key={t.name} className="schema-table">
              <div className="schema-table-name">{t.name}</div>
              <div className="schema-table-columns">{t.columns.join(", ")}</div>
            </div>
          ))}
        </div>
      )}
    </aside>
  );
}
