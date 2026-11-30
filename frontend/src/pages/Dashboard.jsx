import { Link } from "react-router-dom";
import {
  Wallet,
  TrendingUp,
  TrendingDown,
  Sparkles,
  Plus,
  CalendarDays,
} from "lucide-react";
import { useAuth } from "../auth";
import {
  useData,
  money,
  dateLabel,
  today,
  PageHead,
  ErrorMessage,
  Loading,
  Empty,
} from "../components";
export default function Dashboard() {
  const { user } = useAuth();
  const overview = useData("/analytics/overview");
  const trends = useData("/analytics/monthly-trends?months=6");
  const transactions = useData("/transactions?limit=5");
  const planned = useData("/calendar?start_date=" + today() + "&limit=4");
  if (overview.loading) return <Loading />;
  const metrics = overview.data;
  const max = Math.max(
    1,
    ...(trends.data?.trends || []).flatMap((t) => [
      Number(t.income),
      Number(t.expenses),
    ]),
  );
  return (
    <>
      <PageHead
        eyebrow={"WELCOME BACK, " + user.full_name.split(" ")[0].toUpperCase()}
        title="Your money, in perspective."
        description="A little clarity for the decisions ahead."
      >
        <Link className="button primary" to="/transactions?new=1">
          <Plus size={17} />
          Add transaction
        </Link>
      </PageHead>
      <ErrorMessage>
        {overview.error || trends.error || transactions.error || planned.error}
      </ErrorMessage>
      {metrics && (
        <section className="metrics" aria-label="Financial summary">
          <article className="metric balance">
            <span className="metric-label">
              <Wallet size={18} />
              Total balance<span className="currency-tag">EUR</span>
            </span>
            <strong>{money(metrics.current_balance)}</strong>
            <span>All recorded income minus expenses</span>
            <div className="balance-decoration" aria-hidden="true" />
          </article>
          <article className="metric">
            <span className="metric-label">
              <TrendingUp size={18} />
              Total income
            </span>
            <strong>{money(metrics.total_income)}</strong>
            <span className="positive">Money coming in</span>
          </article>
          <article className="metric">
            <span className="metric-label">
              <TrendingDown size={18} />
              Total expenses
            </span>
            <strong>{money(metrics.total_expenses)}</strong>
            <span>Across your recorded transactions</span>
          </article>
          <article className="metric">
            <span className="metric-label">
              <Sparkles size={18} />
              Savings rate
            </span>
            <strong>
              {Number(metrics.savings_rate).toFixed(1)}
              <small>%</small>
            </strong>
            <span>Share of income you have kept</span>
          </article>
        </section>
      )}
      <div className="dashboard-grid">
        <section className="panel trend-panel">
          <div className="panel-head">
            <div>
              <h2>The bigger picture</h2>
              <p>Income and expenses over six months</p>
            </div>
            <span className="quiet-badge">Last 6 months</span>
          </div>
          <div className="legend">
            <span className="legend-income" />
            Income
            <span className="legend-expense" />
            Expenses
          </div>
          <div
            className="chart"
            role="img"
            aria-label={
              (trends.data?.trends || [])
                .map(
                  (t) =>
                    t.period +
                    ": income " +
                    money(t.income) +
                    ", expenses " +
                    money(t.expenses),
                )
                .join("; ") || "No transaction data"
            }
          >
            <div className="chart-guide">
              <span>{money(max)}</span>
              <span>{money(max / 2)}</span>
              <span>€0</span>
            </div>
            <div className="chart-columns">
              {(trends.data?.trends || []).map((t) => (
                <div className="chart-period" key={t.period}>
                  <div className="bar-pair">
                    <div
                      className="bar income"
                      style={{
                        height:
                          Math.max(2, (Number(t.income) / max) * 100) + "%",
                      }}
                    />
                    <div
                      className="bar expense"
                      style={{
                        height:
                          Math.max(2, (Number(t.expenses) / max) * 100) + "%",
                      }}
                    />
                  </div>
                  <span>
                    {new Date(t.year, t.month - 1).toLocaleString("en", {
                      month: "short",
                    })}
                  </span>
                </div>
              ))}
            </div>
          </div>
          <p className="chart-caption">
            {metrics?.total_transactions
              ? "Built from your recorded transactions."
              : "Your story starts with your first transaction."}
          </p>
        </section>
        <section className="insight-panel">
          <div className="insight-icon">
            <Sparkles size={25} />
          </div>
          <p className="eyebrow">A FRESH PERSPECTIVE</p>
          <h2>
            Meet your
            <br />
            <em>money companion.</em>
          </h2>
          <p>
            Turn your financial questions into a conversation. Get insights
            grounded in your own records.
          </p>
          <Link className="button" to="/assistant">
            Ask Kopeyka AI
            <Sparkles size={16} />
          </Link>
          <span className="insight-foot">
            Thoughtful insights. Your decisions.
          </span>
        </section>
      </div>
      <div className="dashboard-grid lower">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Recent transactions</h2>
              <p>The little things that add up</p>
            </div>
            <Link className="text-link" to="/transactions">
              View all
            </Link>
          </div>
          {transactions.data?.length ? (
            <div className="recent-list">
              {transactions.data.map((t) => (
                <div className="recent-row" key={t.id}>
                  <span className={"transaction-icon " + t.type}>
                    {t.type === "income" ? (
                      <TrendingUp size={18} />
                    ) : (
                      <TrendingDown size={18} />
                    )}
                  </span>
                  <div>
                    <strong>{t.description}</strong>
                    <small>
                      {t.category_name} · {dateLabel(t.date)}
                    </small>
                  </div>
                  <strong className={t.type === "income" ? "positive" : ""}>
                    {t.type === "income" ? "+" : "−"}
                    {money(t.amount)}
                  </strong>
                </div>
              ))}
            </div>
          ) : (
            <Empty title="Every little bit counts.">
              Add a transaction to start seeing your spending clearly.
            </Empty>
          )}
        </section>
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>On the horizon</h2>
              <p>Your upcoming planned expenses</p>
            </div>
            <CalendarDays size={18} />
          </div>
          {planned.data?.length ? (
            planned.data.map((item) => (
              <div className="planned-row" key={item.id}>
                <span className="date-chip">{dateLabel(item.date)}</span>
                <div>
                  <strong>{item.title}</strong>
                  <small>{item.is_paid ? "Paid" : "Upcoming"}</small>
                </div>
                <b>{money(item.amount)}</b>
              </div>
            ))
          ) : (
            <Empty title="Space to plan ahead.">
              Give upcoming expenses a place in your calendar.
            </Empty>
          )}
          <Link className="panel-bottom-link" to="/calendar">
            Open your calendar
          </Link>
        </section>
      </div>
    </>
  );
}
