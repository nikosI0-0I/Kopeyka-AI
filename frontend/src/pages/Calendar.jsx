import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Pencil,
  Trash2,
  CheckCircle2,
  Circle,
} from "lucide-react";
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
function EventForm({ item, onClose, onSaved }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Modal
      title={item.id ? "Edit planned expense" : "Plan an expense"}
      onClose={onClose}
    >
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          const values = Object.fromEntries(new FormData(event.currentTarget));
          values.is_paid = item.is_paid || false;
          try {
            await api("/calendar" + (item.id ? "/" + item.id : ""), {
              method: item.id ? "PUT" : "POST",
              body: values,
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
        <Field
          label="Expense name"
          name="title"
          required
          maxLength={150}
          defaultValue={item.title}
          placeholder="Rent, a weekend away, something special…"
        />
        <div className="form-grid">
          <Field
            label="Amount (€)"
            name="amount"
            type="number"
            required
            min="0.01"
            max="9999999999.99"
            step="0.01"
            defaultValue={item.amount}
          />
          <Field
            label="Date"
            name="date"
            type="date"
            required
            defaultValue={item.date || today()}
          />
        </div>
        <Field label="Notes">
          <textarea
            name="notes"
            maxLength={1000}
            rows={3}
            defaultValue={item.notes}
          />
        </Field>
        <ErrorMessage>{error}</ErrorMessage>
        <div className="form-actions">
          <button type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : "Save expense"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
export default function Calendar() {
  const [month, setMonth] = useState(today().slice(0, 7));
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [error, setError] = useState("");
  const [year, m] = month.split("-").map(Number);
  const days = new Date(year, m, 0).getDate();
  const offset = (new Date(year, m - 1, 1).getDay() + 6) % 7;
  const events = useData(
    "/calendar?limit=500&start_date=" +
      month +
      "-01&end_date=" +
      month +
      "-" +
      days,
  );
  const items = events.data || [];
  const payload = (item) => ({
    title: item.title,
    amount: item.amount,
    date: item.date,
    notes: item.notes,
    is_paid: !item.is_paid,
  });
  function move(n) {
    const d = new Date(year, m - 1 + n, 1);
    setMonth(d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0"));
  }
  return (
    <>
      <PageHead
        title="Make room for what’s next."
        description="Plan your expenses before they become surprises."
      >
        <AddButton onClick={() => setEditing({})}>Plan expense</AddButton>
      </PageHead>
      <ErrorMessage>{error || events.error}</ErrorMessage>
      <div className="calendar-summary">
        <span>
          Planned this month
          <strong>
            {money(items.reduce((sum, item) => sum + Number(item.amount), 0))}
          </strong>
        </span>
        <span>
          Still to pay
          <strong>
            {money(
              items
                .filter((i) => !i.is_paid)
                .reduce((sum, item) => sum + Number(item.amount), 0),
            )}
          </strong>
        </span>
        <p>
          Marking an expense paid updates your plan only. Record the payment in
          Transactions to include it in your balance.
        </p>
      </div>
      <section className="panel calendar-panel">
        <div className="panel-head">
          <h2>
            {new Date(year, m - 1).toLocaleDateString("en-GB", {
              month: "long",
              year: "numeric",
            })}
          </h2>
          <div className="calendar-controls">
            <button
              className="icon-button"
              aria-label="Previous month"
              onClick={() => move(-1)}
            >
              <ChevronLeft size={20} />
            </button>
            <button onClick={() => setMonth(today().slice(0, 7))}>Today</button>
            <button
              className="icon-button"
              aria-label="Next month"
              onClick={() => move(1)}
            >
              <ChevronRight size={20} />
            </button>
          </div>
        </div>
        <div className="calendar-week">
          {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((day) => (
            <span key={day}>{day}</span>
          ))}
        </div>
        <div className="calendar-grid">
          {Array.from({ length: offset }, (_, index) => (
            <div className="calendar-blank" key={"empty" + index} />
          ))}
          {Array.from({ length: days }, (_, index) => {
            const day = index + 1;
            const date = month + "-" + String(day).padStart(2, "0");
            const dayItems = items.filter((i) => i.date === date);
            return (
              <button
                className={
                  "calendar-day " + (date === today() ? "is-today" : "")
                }
                key={date}
                aria-label={
                  "Plan expense for " +
                  date +
                  ", " +
                  dayItems.length +
                  " expenses"
                }
                onClick={() => setEditing({ date })}
              >
                <span className="day-number">{day}</span>
                {dayItems.slice(0, 2).map((item) => (
                  <span
                    className={"calendar-entry " + (item.is_paid ? "paid" : "")}
                    key={item.id}
                  >
                    {item.title}
                    <small>{money(item.amount)}</small>
                  </span>
                ))}
                {dayItems.length > 2 && (
                  <span className="more-events">
                    +{dayItems.length - 2} more
                  </span>
                )}
                {!!dayItems.length && <span className="mobile-event-dot" />}
              </button>
            );
          })}
        </div>
      </section>
      <section className="panel month-list">
        <div className="panel-head">
          <h2>This month’s plan</h2>
          <span className="quiet-badge">{items.length} expenses</span>
        </div>
        {events.loading ? (
          <Loading />
        ) : !items.length ? (
          <Empty title="Give tomorrow a little thought.">
            Select a day or add an expense to start planning.
          </Empty>
        ) : (
          items.map((item) => (
            <div className="planned-row" key={item.id}>
              <button
                className="icon-button"
                aria-label={
                  (item.is_paid ? "Mark unpaid: " : "Mark paid: ") + item.title
                }
                onClick={async () => {
                  try {
                    await api("/calendar/" + item.id, {
                      method: "PUT",
                      body: payload(item),
                    });
                    events.reload();
                  } catch (err) {
                    setError(err.message);
                  }
                }}
              >
                {item.is_paid ? (
                  <CheckCircle2 className="positive" />
                ) : (
                  <Circle />
                )}
              </button>
              <div>
                <strong>{item.title}</strong>
                <small>
                  {item.date} · {item.is_paid ? "Paid" : "Upcoming"}
                  {item.notes ? " · " + item.notes : ""}
                </small>
              </div>
              <b>{money(item.amount)}</b>
              <button
                className="icon-button"
                aria-label={"Edit " + item.title}
                onClick={() => setEditing(item)}
              >
                <Pencil size={16} />
              </button>
              <button
                className="icon-button"
                aria-label={"Delete " + item.title}
                onClick={() => setDeleting(item)}
              >
                <Trash2 size={16} />
              </button>
            </div>
          ))
        )}
      </section>
      {editing && (
        <EventForm
          item={editing}
          onClose={() => setEditing(null)}
          onSaved={events.reload}
        />
      )}
      {deleting && (
        <ConfirmDelete
          label={deleting.title}
          onClose={() => setDeleting(null)}
          onConfirm={async () => {
            await api("/calendar/" + deleting.id, { method: "DELETE" });
            events.reload();
          }}
        />
      )}
    </>
  );
}
