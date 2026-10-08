import { useState } from "react";
import "./App.css";

const initialTransactions = [
  { name: "Grocery shopping", category: "Food", date: "Oct 08, 2026", amount: -48.5, icon: "🛒" },
  { name: "Monthly salary", category: "Income", date: "Oct 07, 2026", amount: 1850, icon: "💼" },
  { name: "Coffee shop", category: "Food & Drink", date: "Oct 06, 2026", amount: -8.2, icon: "☕" },
  { name: "Bus pass", category: "Transport", date: "Oct 05, 2026", amount: -30, icon: "🚌" },
  { name: "Internet bill", category: "Utilities", date: "Oct 04, 2026", amount: -25, icon: "📶" },
];

const navItems = [
  { label: "Dashboard", icon: "▦" },
  { label: "Transactions", icon: "↕" },
  { label: "Budgets", icon: "◷" },
  { label: "AI Assistant", icon: "✳" },
];

const spending = [
  { day: "Mon", value: 45 },
  { day: "Tue", value: 72 },
  { day: "Wed", value: 54 },
  { day: "Thu", value: 88 },
  { day: "Fri", value: 63 },
  { day: "Sat", value: 38 },
  { day: "Sun", value: 58 },
];

function App() {
  const [activePage, setActivePage] = useState("Dashboard");
  const [transactions, setTransactions] = useState(initialTransactions);
  const [question, setQuestion] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [newName, setNewName] = useState("");
  const [newAmount, setNewAmount] = useState("");
  const [newCategory, setNewCategory] = useState("Food");

  const income = transactions
    .filter((item) => item.amount > 0)
    .reduce((sum, item) => sum + item.amount, 0);

  const expenses = Math.abs(
    transactions
      .filter((item) => item.amount < 0)
      .reduce((sum, item) => sum + item.amount, 0)
  );

  const balance = income - expenses;

  function addTransaction(event) {
    event.preventDefault();
    const amount = Number(newAmount);
    if (!newName.trim() || !Number.isFinite(amount) || amount <= 0) return;

    setTransactions((items) => [
      {
        name: newName.trim(),
        category: newCategory,
        date: "Oct 09, 2026",
        amount: -amount,
        icon: "💳",
      },
      ...items,
    ]);

    setNewName("");
    setNewAmount("");
    setShowForm(false);
    setActivePage("Transactions");
  }

  function askAssistant(event) {
    event.preventDefault();
    if (!question.trim()) return;

    setQuestion(
      `Your question: "${question}". The AI assistant will be connected to the Kopeyka AI backend in a later step.`
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">₭</div>
          <div>
            <div className="brand-name">kopeyka<span>AI</span></div>
            <div className="brand-caption">PERSONAL FINANCE</div>
          </div>
        </div>

        <div className="nav-caption">WORKSPACE</div>
        <nav className="navigation">
          {navItems.map((item) => (
            <button
              key={item.label}
              className={`nav-item ${activePage === item.label ? "active" : ""}`}
              onClick={() => setActivePage(item.label)}
            >
              <span className="nav-icon">{item.icon}</span>
              {item.label}
              {item.label === "AI Assistant" && <span className="new-tag">AI</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <div className="help-icon">✦</div>
            <strong>Spend smarter.</strong>
            <p>Make every coin count with Kopeyka AI.</p>
            <button onClick={() => setActivePage("AI Assistant")}>
              Explore AI <span>→</span>
            </button>
          </div>
          <div className="profile">
            <div className="avatar">N</div>
            <div className="profile-text">
              <strong>Your account</strong>
              <span>Personal workspace</span>
            </div>
            <span className="profile-dots">···</span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span> <strong>{activePage}</strong>
          </div>
          <div className="topbar-right">
            <span className="date-label">Thursday, October 9</span>
            <button className="notification" aria-label="Notifications">♧</button>
            <div className="top-avatar">N</div>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div>
              <div className="eyebrow"><span className="status-dot" /> YOUR MONEY, IN FOCUS</div>
              <h1>{activePage === "Dashboard" ? "Good things start here." : activePage}</h1>
              <p className="page-subtitle">
                {activePage === "Dashboard"
                  ? "Here's your financial picture at a glance."
                  : `Manage your money with Kopeyka AI's ${activePage.toLowerCase()} tools.`}
              </p>
            </div>
            <button className="primary-button" onClick={() => setShowForm(true)}>
              <span>＋</span> Add transaction
            </button>
          </section>

          {showForm && (
            <form className="transaction-form" onSubmit={addTransaction}>
              <div className="form-heading">
                <strong>Add an expense</strong>
                <button type="button" className="close-button" onClick={() => setShowForm(false)}>×</button>
              </div>
              <label>
                Description
                <input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="e.g. Lunch" required />
              </label>
              <label>
                Amount (€)
                <input type="number" min="0.01" step="0.01" value={newAmount} onChange={(e) => setNewAmount(e.target.value)} placeholder="0.00" required />
              </label>
              <label>
                Category
                <select value={newCategory} onChange={(e) => setNewCategory(e.target.value)}>
                  <option>Food</option>
                  <option>Transport</option>
                  <option>Shopping</option>
                  <option>Utilities</option>
                  <option>Entertainment</option>
                  <option>Other</option>
                </select>
              </label>
              <button className="primary-button" type="submit">Save expense</button>
            </form>
          )}

          {activePage === "Dashboard" && (
            <>
              <section className="summary-grid">
                <article className="summary-card balance-card">
                  <div className="card-top">
                    <span className="card-label">Available balance</span>
                    <span className="card-icon green-icon">€</span>
                  </div>
                  <div className="money-value">€{balance.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
                  <div className="card-foot"><span className="positive">↗ Looking good</span><span>Demo data</span></div>
                </article>
                <article className="summary-card">
                  <div className="card-top">
                    <span className="card-label">Total income</span>
                    <span className="card-icon income-icon">↙</span>
                  </div>
                  <div className="money-value">€{income.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
                  <div className="card-foot"><span className="muted">Money coming in</span></div>
                </article>
                <article className="summary-card">
                  <div className="card-top">
                    <span className="card-label">Total expenses</span>
                    <span className="card-icon expense-icon">↗</span>
                  </div>
                  <div className="money-value">€{expenses.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
                  <div className="card-foot"><span className="muted">Money going out</span></div>
                </article>
              </section>

              <section className="content-grid">
                <article className="panel spending-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Spending overview</h2>
                      <p>Your daily spending at a glance</p>
                    </div>
                    <select className="period-select" defaultValue="This week" aria-label="Spending period">
                      <option>This week</option>
                      <option>This month</option>
                    </select>
                  </div>
                  <div className="chart-total">
                    <strong>€324.70</strong><span className="chart-period"> / this week</span>
                    <span className="chart-badge">DEMO</span>
                  </div>
                  <div className="chart">
                    {spending.map((item) => (
                      <div className="chart-column" key={item.day}>
                        <div className="bar-area">
                          <div
                            className={`bar ${item.day === "Thu" ? "highlight-bar" : ""}`}
                            style={{ height: `${item.value}%` }}
                            title={`${item.value}%`}
                          />
                        </div>
                        <span>{item.day}</span>
                      </div>
                    ))}
                  </div>
                  <div className="chart-note"><span className="legend-dot" /> Daily expenses <span className="chart-note-right">Illustrative data</span></div>
                </article>

                <article className="panel budget-panel">
                  <div className="panel-heading">
                    <div><h2>Monthly budget</h2><p>Keep your spending on track</p></div>
                    <button className="text-button" onClick={() => setActivePage("Budgets")}>View all →</button>
                  </div>
                  <div className="budget-total"><strong>€680</strong><span> of €1,000</span></div>
                  <div className="progress-track"><div className="progress-fill" /></div>
                  <div className="budget-remaining"><span>€320 remaining</span><span>68% used</span></div>
                  <div className="budget-divider" />
                  <div className="budget-tip">
                    <div className="tip-icon">✦</div>
                    <div><strong>You're doing well!</strong><p>You're within your illustrative monthly budget.</p></div>
                  </div>
                </article>
              </section>

              <section className="panel transactions-panel">
                <div className="panel-heading">
                  <div><h2>Recent transactions</h2><p>Keep track of where your money goes</p></div>
                  <button className="text-button" onClick={() => setActivePage("Transactions")}>All transactions →</button>
                </div>
                <div className="transaction-table">
                  <div className="table-header"><span>TRANSACTION</span><span>CATEGORY</span><span>DATE</span><span className="amount-col">AMOUNT</span></div>
                  {transactions.slice(0, 5).map((item, index) => (
                    <div className="transaction-row" key={`${item.name}-${index}`}>
                      <div className="transaction-name"><span className="transaction-icon">{item.icon}</span><strong>{item.name}</strong></div>
                      <span className="category-pill">{item.category}</span>
                      <span className="transaction-date">{item.date}</span>
                      <strong className={`transaction-amount ${item.amount > 0 ? "amount-positive" : ""}`}>
                        {item.amount > 0 ? "+" : "−"}€{Math.abs(item.amount).toFixed(2)}
                      </strong>
                    </div>
                  ))}
                </div>
              </section>
            </>
          )}

          {activePage === "Transactions" && (
            <section className="panel transactions-panel standalone-panel">
              <div className="panel-heading"><div><h2>All transactions</h2><p>Your recent income and expenses</p></div></div>
              <div className="transaction-table">
                <div className="table-header"><span>TRANSACTION</span><span>CATEGORY</span><span>DATE</span><span className="amount-col">AMOUNT</span></div>
                {transactions.map((item, index) => (
                  <div className="transaction-row" key={`${item.name}-${index}`}>
                    <div className="transaction-name"><span className="transaction-icon">{item.icon}</span><strong>{item.name}</strong></div>
                    <span className="category-pill">{item.category}</span>
                    <span className="transaction-date">{item.date}</span>
                    <strong className={`transaction-amount ${item.amount > 0 ? "amount-positive" : ""}`}>
                      {item.amount > 0 ? "+" : "−"}€{Math.abs(item.amount).toFixed(2)}
                    </strong>
                  </div>
                ))}
              </div>
            </section>
          )}

          {activePage === "Budgets" && (
            <section className="panel standalone-panel">
              <div className="panel-heading"><div><h2>Your monthly budget</h2><p>Example limits for your categories</p></div></div>
              {[
                ["Food & groceries", 180, 300, "🛒"],
                ["Transport", 45, 100, "🚌"],
                ["Utilities", 75, 150, "⚡"],
                ["Entertainment", 60, 100, "🎬"],
              ].map(([name, used, limit, icon]) => (
                <div className="budget-category" key={name}>
                  <div className="budget-category-top"><span>{icon} &nbsp;{name}</span><span>€{used} / €{limit}</span></div>
                  <div className="progress-track"><div className="progress-fill" style={{ width: `${(used / limit) * 100}%` }} /></div>
                </div>
              ))}
              <p className="demo-disclaimer">These are sample budgets for the frontend preview, not saved financial records.</p>
            </section>
          )}

          {activePage === "AI Assistant" && (
            <section className="panel ai-panel standalone-panel">
              <div className="ai-hero-icon">✳</div>
              <h2>Your money, explained.</h2>
              <p className="ai-description">Ask questions about spending, budgets, or monthly trends. The real AI service will be connected later.</p>
              <div className="suggestion-list">
                {["How much did I spend on food?", "Can I stay within my budget?", "Summarize my recent expenses"].map((text) => (
                  <button key={text} onClick={() => setQuestion(text)}>{text}<span>↗</span></button>
                ))}
              </div>
              <form className="ai-input-row" onSubmit={askAssistant}>
                <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask Kopeyka AI anything about your money..." />
                <button className="primary-button" type="submit">Ask AI ↑</button>
              </form>
              {question.startsWith("Your question:") && <p className="ai-response">{question}</p>}
              <p className="demo-disclaimer">AI responses are not connected yet. We'll integrate the LLM API after the backend is ready.</p>
            </section>
          )}

          <footer className="footer">
            <span>© 2026 Kopeyka AI</span>
            <span>Small coins. Smarter choices. <b>✳</b></span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;