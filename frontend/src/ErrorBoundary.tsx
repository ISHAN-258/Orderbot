import { Component, type ErrorInfo, type ReactNode } from "react";

/** If one screen breaks, people see a way back instead of a white page. */
export default class ErrorBoundary extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() { return { broken: true }; }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error("Screen broke:", error, info?.componentStack); }
  render() {
    if (!this.state.broken) return this.props.children;
    return (
      <main role="alert" style={{ minHeight: "100dvh", display: "grid", placeContent: "center", justifyItems: "center", gap: 14, padding: 24, textAlign: "center" }}>
        <h1 style={{ fontSize: "1.6rem" }}>The chat did not load</h1>
        <p style={{ maxWidth: "38ch" }}>The page had a problem. Reload it and ask again.</p>
        <button className="btn" onClick={() => window.location.reload()}>Reload</button>
      </main>
    );
  }
}
