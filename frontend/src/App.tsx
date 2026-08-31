import { useEffect, useState } from "react";
import "./App.css";
import { createSession, extractErrorMessage } from "./api/client";
import type { DataSourceResponse } from "./api/types";
import { DataSourcePanel } from "./components/DataSourcePanel";
import { ChatPanel } from "./components/ChatPanel";

function App() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [dataSource, setDataSource] = useState<DataSourceResponse | null>(null);
  const [sessionError, setSessionError] = useState<string | null>(null);

  useEffect(() => {
    createSession()
      .then(setSessionId)
      .catch((err) => setSessionError(extractErrorMessage(err)));
  }, []);

  const ready = Boolean(dataSource && dataSource.tables.length > 0);

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>AI Data Analyst Agent</h1>
        <span className="app-subtitle">Ask questions about your data in plain English</span>
      </header>

      {sessionError ? (
        <div className="session-error">Failed to reach the backend: {sessionError}</div>
      ) : (
        <main className="app-main">
          <DataSourcePanel sessionId={sessionId} dataSource={dataSource} onDataSourceChange={setDataSource} />
          <ChatPanel sessionId={sessionId} ready={ready} />
        </main>
      )}
    </div>
  );
}

export default App;
