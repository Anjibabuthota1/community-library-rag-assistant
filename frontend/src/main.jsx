import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const suggestions = [
  "What are the library opening hours?",
  "How do I become a member?",
  "What is the fine for overdue books?",
];

function Icon({ name }) {
  const icons = {
    library: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H10v16H6.5A2.5 2.5 0 0 0 4 21.5v-16Zm16 0A2.5 2.5 0 0 0 17.5 3H14v16h3.5a2.5 2.5 0 0 1 2.5 2.5v-16Z" />
      </svg>
    ),
    send: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="m3 20 18-8L3 4v6l13 2-13 2v6Z" />
      </svg>
    ),
    chat: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 3h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 4v-4H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Zm2 5v2h12V8H6Zm0 4v2h8v-2H6Z" />
      </svg>
    ),
    document: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M6 2h8l4 4v16H6V2Zm7 2v4h4l-4-4ZM9 11v2h6v-2H9Zm0 4v2h6v-2H9Z" />
      </svg>
    ),
    plus: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M11 5h2v6h6v2h-6v6h-2v-6H5v-2h6V5Z" />
      </svg>
    ),
    menu: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 6h16v2H4V6Zm0 5h16v2H4v-2Zm0 5h16v2H4v-2Z" />
      </svg>
    ),
  };
  return icons[name] || null;
}

function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hello! I can help you find information in the Community Library policy. What would you like to know?",
    },
  ]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [health, setHealth] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    fetch("/api/health")
      .then((response) => response.json())
      .then(setHealth)
      .catch(() => setHealth({ status: "error", detail: "API unavailable" }));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  function startNewChat() {
    setMessages([
      {
        role: "assistant",
        content:
          "Hello! I can help you find information in the Community Library policy. What would you like to know?",
      },
    ]);
    setSidebarOpen(false);
  }

  async function submitQuestion(text) {
    const value = text.trim();
    if (!value || loading) return;

    setMessages((current) => [...current, { role: "user", content: value }]);
    setQuestion("");
    setLoading(true);

    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: value }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to answer that question.");
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: data.answer,
          sources: data.sources,
          detail: data.detail,
          mode: data.mode,
        },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        { role: "assistant", content: error.message, isError: true },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    submitQuestion(question);
  }

  return (
    <main className="app-shell">
      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}
      <section className="chat-card">
        <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
          <div className="sidebar-brand">
            <div className="brand-mark"><Icon name="library" /></div>
            <div className="brand-copy">
              <strong>Community Library</strong>
              <span>Policy Assistant</span>
            </div>
          </div>

          <button type="button" className="new-chat" onClick={startNewChat}>
            <Icon name="plus" />
            New conversation
          </button>

          <nav className="primary-nav" aria-label="Primary navigation">
            <button type="button" className="nav-item active">
              <Icon name="chat" />
              <span>Assistant</span>
            </button>
            <button type="button" className="nav-item">
              <Icon name="document" />
              <span>Policy document</span>
            </button>
          </nav>

          <div className="sidebar-footer">
            <div className="policy-state">
              <span className="state-icon"><Icon name="document" /></span>
              <div>
                <strong>Policy source</strong>
                <span>Community Library PDF</span>
              </div>
            </div>
          </div>
        </aside>

        <div className="workspace">
          <header className="chat-header">
            <div className="header-title">
              <button
                type="button"
                className="mobile-menu"
                aria-label="Open navigation"
                onClick={() => setSidebarOpen(true)}
              >
                <Icon name="menu" />
              </button>
              <div>
                <h1>Policy Assistant</h1>
                <p>Answers grounded in the official policy</p>
              </div>
            </div>
            <div className={`status ${health?.status === "ok" ? "online" : ""}`}>
              <i />
              <span>{health?.status === "ok" ? "Policy ready" : "Connecting"}</span>
            </div>
          </header>

          <div className="chat-body">
            <div className="conversation">
              {messages.map((message, index) => (
                <article key={index} className={`message ${message.role}`}>
                  {message.role === "assistant" && (
                    <div className="assistant-avatar"><Icon name="library" /></div>
                  )}
                  <div className="message-stack">
                    {message.role === "assistant" && (
                      <div className="message-label">Policy Assistant</div>
                    )}
                    <div className={`bubble ${message.isError ? "error" : ""}`}>
                      {message.content}
                    </div>
                    {message.sources?.length > 0 && (
                      <div className="sources">
                        <strong>Referenced sources</strong>
                        <div className="source-list">
                          {message.sources.map((source) => (
                            <span key={source}>
                              <Icon name="document" />
                              {source}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                    {message.detail && <p className="detail">{message.detail}</p>}
                  </div>
                </article>
              ))}

              {loading && (
                <article className="message assistant">
                  <div className="assistant-avatar"><Icon name="library" /></div>
                  <div className="message-stack">
                    <div className="message-label">Policy Assistant</div>
                    <div className="bubble typing" aria-label="Searching the policy">
                      <i /><i /><i />
                    </div>
                  </div>
                </article>
              )}

              {messages.length === 1 && (
                <div className="suggestions">
                  <p>Suggested questions</p>
                  <div>
                    {suggestions.map((suggestion) => (
                      <button
                        type="button"
                        key={suggestion}
                        onClick={() => submitQuestion(suggestion)}
                      >
                        <span>{suggestion}</span>
                        <span aria-hidden="true">→</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div ref={endRef} />
            </div>
          </div>

          <footer className="composer">
            <form onSubmit={handleSubmit}>
              <input
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ask about the policy..."
                aria-label="Policy question"
                maxLength={2000}
                disabled={loading}
              />
              <button
                type="submit"
                className="send-button"
                aria-label="Send question"
                disabled={!question.trim() || loading}
              >
                <Icon name="send" />
              </button>
            </form>
            <p>AI-generated answers should be verified against the policy document.</p>
          </footer>
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
