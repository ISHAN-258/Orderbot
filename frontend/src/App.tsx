import { useState, useRef, useEffect } from "react";
import { sendMessage, resetDemo, type ChatMessage, type ToolCall } from "./api";
import "./App.css";

type Msg = ChatMessage & { tools?: ToolCall[] };

// Demo customers from backend/data (fake people, fake orders)
const DEMO_CUSTOMERS = [
  { name: "Ishan Tripathi", email: "ishan@example.com", orders: "1001–1004" },
  { name: "Priya Sharma", email: "priya@example.com", orders: "1005–1006" },
  { name: "Rahul Verma", email: "rahul@example.com", orders: "1007–1010" },
  { name: "Ananya Gupta", email: "ananya@example.com", orders: "1011–1014" },
];

const PROMPTS = [
  "Where is my order 1009?",
  "What's in order 1004 and how much was it?",
  "Track order 1003 step by step",
  "Show all orders for priya@example.com",
  "Cancel order 1002, my email is ishan@example.com",
  "Mera order 1015 kab aayega?",
];

const TOOL_LABEL: Record<string, string> = {
  get_order_status: "Checked status",
  get_order_items: "Looked up items",
  track_shipment: "Pulled tracking",
  get_customer_orders: "Listed orders",
  request_cancellation: "Cancellation",
};

// Light formatting for bot replies: **bold** only, no HTML injection
function Rich({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return <>{parts.map((p, i) => (p.startsWith("**") && p.endsWith("**") ? <b key={i}>{p.slice(2, -2)}</b> : p))}</>;
}

function toolText(t: ToolCall) {
  const id = t.args.order_id ? ` #${t.args.order_id}` : "";
  return `${TOOL_LABEL[t.name] ?? t.name}${id}`;
}

export default function App() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tokensRemaining, setTokensRemaining] = useState<number | null>(null);
  const [showInfo, setShowInfo] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send(text: string) {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setError(null);
    const history: ChatMessage[] = messages.map(({ role, content }) => ({ role, content }));
    const next: Msg[] = [...messages, { role: "user", content: trimmed }];
    setMessages(next);
    setInput("");
    setLoading(true);
    try {
      const res = await sendMessage(trimmed, history);
      setMessages([...next, { role: "assistant", content: res.reply, tools: res.tools_used }]);
      setTokensRemaining(res.tokens_remaining);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  }

  async function reset() {
    setMessages([]);
    setError(null);
    try { await resetDemo(); } catch { /* fine: only works with demo data */ }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send(input);
    }
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="sidebar-header">
          <span className="mark">◧</span>
          <h1>Ordo</h1>
          <span className="tag">order support bot</span>
        </div>
        <p className="sidebar-copy">
          An AI agent for a demo store. It answers by choosing the right
          database lookup itself — status, items, tracking, order history,
          even cancellations. All customers and orders here are fake.
        </p>

        <div className="sample-block">
          <h2>Demo customers</h2>
          <ul className="customers">
            {DEMO_CUSTOMERS.map((c) => (
              <li key={c.email}>
                <button type="button" onClick={() => { setInput((v) => (v ? v + " " : "") + c.email); inputRef.current?.focus(); }} title="Add this email to your message">
                  <span>{c.name}</span>
                  <span className="mono">{c.orders}</span>
                </button>
              </li>
            ))}
          </ul>
          <p className="hint">Tap a name to add their email. Order lists and cancellations need the email.</p>
        </div>

        <div className="sample-block">
          <h2>How it works</h2>
          <button type="button" className="link" onClick={() => setShowInfo((s) => !s)}>
            {showInfo ? "Hide" : "Show"} the flow
          </button>
          {showInfo && (
            <ol className="flow">
              <li>Your message goes to the FastAPI backend (keys never reach the browser).</li>
              <li>The LLM sees only 5 tool descriptions and picks one, with arguments.</li>
              <li>The backend runs a fixed, parameterised SQL query — the model never writes SQL.</li>
              <li>The result goes back to the model, which replies in plain words.</li>
              <li>Guardrails: email check for private data, 4 tool rounds max, daily token budget.</li>
            </ol>
          )}
        </div>

        <div className="sidebar-foot">
          {tokensRemaining !== null && (
            <div className="budget">
              <span>Demo budget left today</span>
              <strong>{tokensRemaining.toLocaleString()} tokens</strong>
            </div>
          )}
          <button type="button" className="reset" onClick={reset}>Reset demo</button>
          <p style={{ marginTop: 12, fontSize: 13 }}><a href="https://ishantripathi.in" target="_blank" rel="noopener noreferrer" title="Ishan Tripathi" style={{ color: "inherit" }}><svg viewBox="8 0 32 47" width="11" height="16" fill="currentColor" aria-hidden="true"><rect x="17" y="2" width="12" height="12" rx="2" transform="rotate(14 23 8)"/><rect x="17" y="19" width="14" height="12" rx="2"/><rect x="10" y="34" width="28" height="12" rx="2"/></svg> An Ishan build</a></p>
        </div>
      </aside>

      <main className="chat">
        {messages.length === 0 && (
          <div className="empty-state">
            <p>Ask about an order.</p>
            <p className="empty-sub">Try one of these — English, Hindi or Hinglish all work.</p>
            <div className="chips">
              {PROMPTS.map((p) => (
                <button key={p} type="button" className="chip" onClick={() => send(p)}>{p}</button>
              ))}
            </div>
          </div>
        )}

        <div className="messages">
          {messages.map((m, i) => (
            <div key={i} className={`bubble-row ${m.role}`}>
              <div className="bubble-col">
                {m.tools && m.tools.length > 0 && (
                  <div className="tools" aria-label="Database lookups">
                    {m.tools.map((t, j) => (
                      <span key={j} className={`tool ${t.ok ? "ok" : "fail"}`} title={`${t.name}(${JSON.stringify(t.args)})`}>
                        <span className="mono">⚙</span> {toolText(t)}
                      </span>
                    ))}
                  </div>
                )}
                <div className={`bubble ${m.role}`}>{m.role === "assistant" ? <Rich text={m.content} /> : m.content}</div>
              </div>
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
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="e.g. Where is my order 1009?"
            rows={1}
            maxLength={500}
          />
          <button onClick={() => send(input)} disabled={loading || !input.trim()}>
            Send
          </button>
        </div>
      </main>
    </div>
  );
}
