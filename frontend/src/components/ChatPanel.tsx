import { useEffect, useRef, useState } from "react";
import type { ChatMessage } from "../api/types";
import { extractErrorMessage, sendChatMessage } from "../api/client";
import { MessageBubble } from "./MessageBubble";

interface Props {
  sessionId: string | null;
  ready: boolean;
}

export function ChatPanel({ sessionId, ready }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function handleSend() {
    const text = input.trim();
    if (!text || !sessionId || sending) return;

    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setInput("");
    setSending(true);

    try {
      const response = await sendChatMessage(sessionId, text);
      setMessages((prev) => [...prev, { role: "assistant", content: response.answer, response }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", content: `Error: ${extractErrorMessage(err)}` }]);
    } finally {
      setSending(false);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <section className="chat-panel">
      <div className="chat-scroll" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="chat-empty-state">
            {ready
              ? "Ask a question about your data — e.g. \"how many rows are there\" or \"show me a bar chart of revenue by region\"."
              : "Upload a CSV or connect a database to get started."}
          </div>
        )}
        {messages.map((m, i) => (
          <MessageBubble key={i} message={m} />
        ))}
        {sending && <div className="chat-thinking">Thinking…</div>}
      </div>

      <div className="chat-input-row">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={ready ? "Ask a question about your data…" : "Connect a data source first…"}
          disabled={!ready || sending}
          rows={2}
        />
        <button onClick={handleSend} disabled={!ready || sending || !input.trim()}>
          Send
        </button>
      </div>
    </section>
  );
}
