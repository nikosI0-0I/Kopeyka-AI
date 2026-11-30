import { useState } from "react";
import { Pencil, Trash2, PieChart } from "lucide-react";
import { api } from "../api";
import {
  useData,
  money,
  today,
  PageHead,
  ErrorMessage,
  Loading,
  Empty,
  AddButton,
  Modal,
  Field,
  ConfirmDelete,
} from "../components";
function BudgetForm({ item, categories, period, onClose, onSaved }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Modal
      title={item.id ? "Edit budget" : "Set a monthly budget"}
      onClose={onClose}
    >
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          const values = Object.fromEntries(new FormData(e.currentTarget));
          const [year, month] = values.period.split("-").map(Number);
          const body = { monthly_limit: values.monthly_limit, year, month };
          if (!item.id) body.category_id = Number(values.category_id);
          try {
            await api("/budgets" + (item.id ? "/" + item.id : ""), {
              method: item.id ? "PUT" : "POST",
              body,
            });
            onSaved();
            onClose();
          } catch (err) {
            setError(err.message);
          } finally {
            setBusy(false);
          }
        }}
      >
        {!item.id && (
          <Field label="Expense category">
            <select name="category_id" required>
              <option value="">Choose a category</option>
              {categories
                .filter((c) => c.type === "expense")
                .map((c) => (
                  <option value={c.id} key={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </Field>
        )}
        <Field
          label="Monthly limit (€)"
          name="monthly_limit"
          type="number"
          min="0.01"
          max="9999999999.99"
          step="0.01"
          required
          defaultValue={item.monthly_limit}
        />
        <Field
          label="Month"
          name="period"
          type="month"
          min="2000-01"
          max="2100-12"
          required
          defaultValue={
            item.id
              ? item.year + "-" + String(item.month).padStart(2, "0")
              : period
          }
        />
        <ErrorMessage>{error}</ErrorMessage>
        <div className="form-actions">
          <button type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : "Save budget"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
export default function Budgets() {
  const [period, setPeriod] = useState(today().slice(0, 7));
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [year, month] = period.split("-");
  const budgets = useData("/budgets?year=" + year + "&month=" + month);
  const categories = useData("/categories");
  return (
    <>
      <PageHead
        title="A plan for every penny."
        description="Set gentle boundaries. Make progress at your own pace."
      >
        <input
          aria-label="Budget month"
          type="month"
          min="2000-01"
          max="2100-12"
          value={period}
          onChange={(e) => {
            if (e.target.value) setPeriod(e.target.value);
          }}
        />
        <AddButton onClick={() => setEditing({})}>Set budget</AddButton>
      </PageHead>
      <ErrorMessage>{budgets.error || categories.error}</ErrorMessage>
      {budgets.loading ? (
        <Loading />
      ) : !budgets.data?.length ? (
        <section className="panel">
          <Empty
            title="A little intention goes a long way."
            action={
              <AddButton onClick={() => setEditing({})}>
                Set your first budget
              </AddButton>
            }
          >
            Choose a category and set a monthly spending limit.
          </Empty>
        </section>
      ) : (
        <div className="budget-grid">
          {budgets.data.map((b) => (
            <article className="panel budget-card" key={b.id}>
              <div className="budget-heading">
                <span className="small-icon">
                  <PieChart size={20} />
                </span>
                <h2>{b.category_name}</h2>
                <button
                  className="icon-button"
                  aria-label={"Edit " + b.category_name}
                  onClick={() => setEditing(b)}
                >
                  <Pencil size={16} />
                </button>
                <button
                  className="icon-button"
                  aria-label={"Delete " + b.category_name}
                  onClick={() => setDeleting(b)}
                >
                  <Trash2 size={16} />
                </button>
              </div>
              <p className="budget-amount">
                {money(b.spent)} <span>of {money(b.monthly_limit)}</span>
              </p>
              <progress
                aria-label={b.category_name + " budget used"}
                max="100"
                value={Math.min(100, b.utilization_percentage)}
              />
              <div
                className={
                  "budget-detail " + (b.is_over_budget ? "negative" : "")
                }
              >
                <span>
                  {b.is_over_budget
                    ? money(-Number(b.remaining)) + " over budget"
                    : money(b.remaining) + " left to spend"}
                </span>
                <b>{b.utilization_percentage.toFixed(0)}%</b>
              </div>
            </article>
          ))}
        </div>
      )}
      {editing && (
        <BudgetForm
          item={editing}
          categories={categories.data || []}
          period={period}
          onClose={() => setEditing(null)}
          onSaved={budgets.reload}
        />
      )}
      {deleting && (
        <ConfirmDelete
          label={deleting.category_name + " budget"}
          onClose={() => setDeleting(null)}
          onConfirm={async () => {
            await api("/budgets/" + deleting.id, { method: "DELETE" });
            budgets.reload();
          }}
        />
      )}
    </>
  );
}
