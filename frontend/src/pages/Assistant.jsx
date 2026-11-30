import { useState } from "react";
import { Sparkles, Send } from "lucide-react";
import { api } from "../api";
import { PageHead, ErrorMessage } from "../components";
export default function Assistant() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function ask(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text) return;
    setBusy(true);
    setError("");
    try {
      const result = await api("/ai/chat", {
        method: "POST",
        body: { message: text },
      });
      setMessages([...messages, { question: text, answer: result.answer }]);
      setQuestion("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHead
        title="Let’s talk about your money."
        description="A thoughtful companion for your financial questions."
      />
      <section className="panel assistant-panel">
        {!messages.length && (
          <div className="assistant-welcome">
            <span className="insight-icon">
              <Sparkles size={30} />
            </span>
            <h2>A little insight can change a lot.</h2>
            <p>
              Ask about your spending, budgets, or the bigger picture.
              <br />
              Each answer uses your current financial records.
            </p>
            <div className="suggestions">
              {[
                "Where am I spending the most?",
                "How are my budgets doing?",
                "Summarize my financial health.",
              ].map((text) => (
                <button key={text} onClick={() => setQuestion(text)}>
                  {text}
                </button>
              ))}
            </div>
          </div>
        )}
        <div
          className="chat-history"
          role="log"
          aria-label="Financial assistant conversation"
          aria-live="polite"
        >
          {messages.map((message, index) => (
            <div key={index}>
              <div className="chat-question">{message.question}</div>
              <div className="chat-answer">
                <Sparkles size={18} />
                <p>{message.answer}</p>
              </div>
            </div>
          ))}
          {busy && <p role="status">Looking at your financial picture…</p>}
        </div>
        <ErrorMessage>{error}</ErrorMessage>
        <form className="chat-form" onSubmit={ask}>
          <textarea
            aria-label="Your financial question"
            placeholder="What’s on your mind?"
            rows={2}
            maxLength={1000}
            required
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button
            className="primary"
            disabled={busy || !question.trim()}
            aria-label="Send question"
          >
            <Send size={19} />
          </button>
        </form>
        <p className="assistant-foot">
          AI responses may be imperfect. Review the numbers before making
          decisions.
        </p>
      </section>
    </>
  );
}
