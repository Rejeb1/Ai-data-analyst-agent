import { useState } from "react";
import type { ToolStep } from "../api/types";

export function SqlBadge({ sqlUsed, steps }: { sqlUsed: string[]; steps: ToolStep[] }) {
  const [open, setOpen] = useState(false);

  if (steps.length === 0) return null;

  return (
    <div className="sql-badge">
      <button className="sql-badge-toggle" onClick={() => setOpen((v) => !v)}>
        {open ? "Hide" : "Show"} agent steps ({steps.length})
      </button>
      {open && (
        <div className="sql-badge-body">
          {sqlUsed.length > 0 && (
            <div className="sql-list">
              {sqlUsed.map((sql, i) => (
                <pre key={i} className="sql-snippet">
                  {sql}
                </pre>
              ))}
            </div>
          )}
          <ol className="step-list">
            {steps.map((step, i) => (
              <li key={i} className={step.error ? "step-error" : "step-ok"}>
                <span className="step-tool">{step.tool}</span>
                <code className="step-input">{JSON.stringify(step.input)}</code>
                {step.error && <span className="step-error-label">error</span>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
