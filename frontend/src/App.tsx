import { useState, useRef, useEffect } from "react";
import { sendMessage, type ChatMessage } from "./api";
import "./App.css";

const SAMPLE_MAP: { range: string; name: string }[] = [
  { range: "1001–1002", name: "Ishan Tripathi" },
  { range: "1003–1004", name: "Priya Sharma" },
  { range: "1005–1006", name: "Rahul Verma" },
  { range: "1007–1008", name: "Ananya Gupta" },
  { range: "1009–1010", name: "Karan Mehta" },
];

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tokensRemaining, setTokensRemaining] = useState<number | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend() {
    const trimmed = input.trim();
    if (!trimmed || loading) return;

    setError(null);
    const nextMessages: ChatMessage[] = [
      ...messages,
      { role: "user", content: trimmed },
    ];
    setMessages(nextMessages);
    setInput("");
    setLoading(true);

    try {
      const res = await sendMessage(trimmed, messages);
      setMessages([...nextMessages, { role: "assistant", content: res.reply }]);
      setTokensRemaining(res.tokens_remaining);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="sidebar-header">
          <span className="mark">◧</span>
          <h1>Order Status</h1>
        </div>
        <p className="sidebar-copy">
          Ask about a shipment — status, contents, delivery, or a
          customer's full order history.
        </p>

        <div className="sample-block">
          <h2>Sample order IDs</h2>
          <ul>
            {SAMPLE_MAP.map((row) => (
              <li key={row.range}>
                <span className="mono">{row.range}</span>
                <span className="arrow">→</span>
                <span>{row.name}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="sample-block">
          <h2>Try asking</h2>
          <ul className="prompts">
            <li>"What's in order 1007?"</li>
            <li>"Has 1002 been delivered?"</li>
            <li>"What has Priya ordered?"</li>
          </ul>
        </div>

        {tokensRemaining !== null && (
          <div className="budget">
            <span>Daily budget left</span>
            <strong>{tokensRemaining.toLocaleString()} tokens</strong>
          </div>
        )}
      </aside>

      <main className="chat">
        {messages.length === 0 && (
          <div className="empty-state">
            <p>No messages yet.</p>
            <p className="empty-sub">
              Type an order number or a customer name to get started.
            </p>
          </div>
        )}

        <div className="messages">
          {messages.map((m, i) => (
            <div key={i} className={`bubble-row ${m.role}`}>
              <div className={`bubble ${m.role}`}>{m.content}</div>
            </div>
          ))}
          {loading && (
            <div className="bubble-row assistant">
              <div className="bubble assistant loading">
                <span className="dot" />
                <span className="dot" />
                <span className="dot" />
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {error && <div className="error-banner">{error}</div>}

        <div className="composer">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="e.g. Where is my order #1002?"
            rows={1}
          />
          <button onClick={handleSend} disabled={loading || !input.trim()}>
            Send
          </button>
        </div>
      </main>
    </div>
  );
}
