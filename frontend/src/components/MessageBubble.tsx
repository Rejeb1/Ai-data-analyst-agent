import type { ChatMessage } from "../api/types";
import { SqlBadge } from "./SqlBadge";
import { TablePreview } from "./TablePreview";
import { ChartView } from "./ChartView";

export function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";

  return (
    <div className={`message-row ${isUser ? "message-row-user" : "message-row-assistant"}`}>
      <div className={`message-bubble ${isUser ? "message-bubble-user" : "message-bubble-assistant"}`}>
        <div className="message-content">{message.content}</div>

        {message.response && (
          <div className="message-artifacts">
            <SqlBadge sqlUsed={message.response.sql_used} steps={message.response.steps} />
            {message.response.table && <TablePreview table={message.response.table} />}
            {message.response.chart && <ChartView chart={message.response.chart} />}
          </div>
        )}
      </div>
    </div>
  );
}
