export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ToolCall {
  name: string;
  args: Record<string, unknown>;
  ok: boolean;
}

export interface ChatResponse {
  reply: string;
  history: ChatMessage[];
  tokens_remaining: number;
  tools_used: ToolCall[];
}

// Same domain on Vercel (and through the Vite proxy locally).
// Set VITE_API_BASE only if the API lives on another domain.
const API_BASE = import.meta.env.VITE_API_BASE || "";

async function post<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    const detail = typeof data?.detail === "string" ? data.detail : null;
    throw new Error(detail || (res.status === 504 ? "The server took too long. Try again." : `Request failed (${res.status})`));
  }
  return res.json();
}

export const sendMessage = (message: string, history: ChatMessage[]) =>
  post<ChatResponse>("/api/chat", { message, history });

export const resetDemo = () => post<{ status: string }>("/api/reset");
