import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Upload, Pencil, Trash2, Search } from "lucide-react";
import { api } from "../api";
import {
  useData,
  money,
  dateLabel,
  today,
  PageHead,
  ErrorMessage,
  Loading,
  Empty,
  AddButton,
  Modal,
  Field,
  ConfirmDelete,
  Pager,
} from "../components";
function TransactionForm({ item, categories, onClose, onSaved }) {
  const [type, setType] = useState(item?.type || "expense");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Modal
      title={item?.id ? "Edit transaction" : "Add transaction"}
      onClose={onClose}
    >
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          setError("");
          const values = Object.fromEntries(new FormData(event.currentTarget));
          values.category_id = Number(values.category_id);
          try {
            await api("/transactions" + (item?.id ? "/" + item.id : ""), {
              method: item?.id ? "PUT" : "POST",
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
          label="Description"
          name="description"
          required
          maxLength={255}
          defaultValue={item?.description}
          placeholder="What was it for?"
        />
        <div className="form-grid">
          <Field
            label="Amount (€)"
            name="amount"
            type="number"
            step="0.01"
            min="0.01"
            max="9999999999.99"
            required
            defaultValue={item?.amount}
            placeholder="0.00"
          />
          <Field label="Type">
            <select
              name="type"
              value={type}
              onChange={(event) => setType(event.target.value)}
            >
              <option value="expense">Expense</option>
              <option value="income">Income</option>
            </select>
          </Field>
        </div>
        <Field label="Category">
          <select
            name="category_id"
            key={type}
            defaultValue={item?.type === type ? item?.category_id : ""}
            required
          >
            <option value="">Choose a category</option>
            {categories
              .filter((c) => c.type === type)
              .map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
          </select>
        </Field>
        <Field
          label="Date"
          name="date"
          type="date"
          required
          defaultValue={item?.date || today()}
        />
        <ErrorMessage>{error}</ErrorMessage>
        <div className="form-actions">
          <button type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : "Save transaction"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
function ImportCSV({ onClose, onSaved }) {
  const [preview, setPreview] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Modal title="Import transactions" onClose={onClose}>
      <p className="muted">
        Upload a CSV up to 5 MB. Include date, amount, description, category,
        and type columns.
      </p>
      {!preview && (
        <form
          onSubmit={async (event) => {
            event.preventDefault();
            setBusy(true);
            setError("");
            try {
              setPreview(
                await api("/imports/csv/preview", {
                  method: "POST",
                  body: new FormData(event.currentTarget),
                }),
              );
            } catch (err) {
              setError(err.message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <Field
            label="CSV file"
            name="file"
            type="file"
            accept=".csv,text/csv"
            required
          />
          <button className="primary" disabled={busy}>
            {busy ? "Reading file…" : "Preview import"}
          </button>
        </form>
      )}
      {preview && !result && (
        <>
          <div className="import-stats">
            <span>
              <b>{preview.valid_rows}</b> valid
            </span>
            <span>
              <b>{preview.duplicate_rows}</b> duplicates
            </span>
            <span>
              <b>{preview.invalid_rows}</b> invalid
            </span>
          </div>
          <div className="import-preview">
            {preview.rows.slice(0, 30).map((row) => (
              <div key={row.row_number}>
                <b>Row {row.row_number}</b>
                <span>{row.description || "Missing description"}</span>
                <small>
                  {row.validation_errors.map((e) => e.message).join("; ") ||
                    (row.is_duplicate
                      ? "Duplicate — will be skipped"
                      : money(row.amount))}
                </small>
              </div>
            ))}
          </div>
          <p className="muted">
            Showing up to 30 rows. Invalid rows and duplicates will be skipped.
            Review the counts before importing.
          </p>
          <button
            className="primary"
            disabled={busy || !preview.valid_rows}
            onClick={async () => {
              setBusy(true);
              setError("");
              try {
                setResult(
                  await api("/imports/csv/confirm", {
                    method: "POST",
                    body: {
                      import_id: preview.import_id,
                      skip_duplicates: true,
                      skip_invalid: true,
                    },
                  }),
                );
                onSaved();
              } catch (err) {
                setError(err.message);
              } finally {
                setBusy(false);
              }
            }}
          >
            {busy
              ? "Importing…"
              : "Import " + preview.valid_rows + " transactions"}
          </button>
        </>
      )}
      {result && (
        <div role="status" className="success-message">
          <h3>Import complete</h3>
          <p>
            {result.imported_count} imported · {result.skipped_duplicates_count}{" "}
            duplicates skipped · {result.failed_count} invalid rows
          </p>
          <button onClick={onClose}>Done</button>
        </div>
      )}
      <ErrorMessage>{error}</ErrorMessage>
    </Modal>
  );
}
export default function Transactions() {
  const [params, setParams] = useSearchParams();
  const [editing, setEditing] = useState(params.has("new") ? {} : null);
  const [importing, setImporting] = useState(false);
  const [deleting, setDeleting] = useState(null);
  const [page, setPage] = useState(0);
  const [filters, setFilters] = useState({
    type: "",
    category_id: "",
    start_date: "",
    end_date: "",
  });
  const query = new URLSearchParams({
    skip: page * 20,
    limit: 20,
    ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)),
  });
  const records = useData("/transactions?" + query);
  const categories = useData("/categories");
  const filter = (key, value) => {
    setFilters({ ...filters, [key]: value });
    setPage(0);
  };
  function close() {
    setEditing(null);
    if (params.has("new")) setParams({});
  }
  return (
    <>
      <PageHead
        title="Every little transaction."
        description="Keep track of what comes in and what goes out."
      >
        <button onClick={() => setImporting(true)}>
          <Upload size={17} />
          Import CSV
        </button>
        <AddButton onClick={() => setEditing({})}>Add transaction</AddButton>
      </PageHead>
      <ErrorMessage>{records.error || categories.error}</ErrorMessage>
      <section className="panel">
        <div className="filters">
          <span className="filter-caption">
            <Search size={17} />
            Filter records
          </span>
          <select
            aria-label="Transaction type"
            value={filters.type}
            onChange={(e) => filter("type", e.target.value)}
          >
            <option value="">All types</option>
            <option value="income">Income</option>
            <option value="expense">Expenses</option>
          </select>
          <select
            aria-label="Category filter"
            value={filters.category_id}
            onChange={(e) => filter("category_id", e.target.value)}
          >
            <option value="">All categories</option>
            {categories.data?.map((c) => (
              <option value={c.id} key={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <input
            aria-label="Start date"
            type="date"
            value={filters.start_date}
            onChange={(e) => filter("start_date", e.target.value)}
          />
          <input
            aria-label="End date"
            type="date"
            value={filters.end_date}
            onChange={(e) => filter("end_date", e.target.value)}
          />
        </div>
        {records.loading ? (
          <Loading />
        ) : records.data?.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Description</th>
                  <th>Category</th>
                  <th>Date</th>
                  <th className="number">Amount</th>
                  <th>
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {records.data.map((t) => (
                  <tr key={t.id}>
                    <td>
                      <strong>{t.description}</strong>
                      <small className="mobile-type">{t.type}</small>
                    </td>
                    <td>
                      <span className="category-pill">{t.category_name}</span>
                    </td>
                    <td>
                      {dateLabel(t.date)} {t.date.slice(0, 4)}
                    </td>
                    <td
                      className={
                        "number " + (t.type === "income" ? "positive" : "")
                      }
                    >
                      {t.type === "income" ? "+" : "−"}
                      {money(t.amount)}
                    </td>
                    <td className="row-actions">
                      <button
                        className="icon-button"
                        aria-label={"Edit " + t.description}
                        onClick={() => setEditing(t)}
                      >
                        <Pencil size={16} />
                      </button>
                      <button
                        className="icon-button"
                        aria-label={"Delete " + t.description}
                        onClick={() => setDeleting(t)}
                      >
                        <Trash2 size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty title="Nothing here yet.">
            Add your first transaction, import a CSV, or adjust your filters.
          </Empty>
        )}
        <Pager
          page={page}
          setPage={setPage}
          count={records.data?.length || 0}
        />
      </section>
      {editing && (
        <TransactionForm
          item={editing}
          categories={categories.data || []}
          onClose={close}
          onSaved={records.reload}
        />
      )}
      {importing && (
        <ImportCSV
          onClose={() => setImporting(false)}
          onSaved={records.reload}
        />
      )}
      {deleting && (
        <ConfirmDelete
          label={deleting.description}
          onClose={() => setDeleting(null)}
          onConfirm={async () => {
            await api("/transactions/" + deleting.id, { method: "DELETE" });
            records.reload();
          }}
        />
      )}
    </>
  );
}
