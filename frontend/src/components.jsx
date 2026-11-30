import { useEffect, useRef, useState } from "react";
import { X, LoaderCircle, Wallet, Plus } from "lucide-react";
import { api } from "./api";
export const money = (value) =>
  new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR" }).format(
    Number(value || 0),
  );
export const dateLabel = (value) =>
  new Date(value + "T12:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
  });
export const today = () => {
  const d = new Date();
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
};
export function useData(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let live = true;
    setLoading(true);
    setError("");
    api(path)
      .then((result) => {
        if (live) setData(result);
      })
      .catch((err) => {
        if (live) setError(err.message);
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => {
      live = false;
    };
  }, [path, revision]);
  return {
    data,
    error,
    loading,
    reload: () => setRevision((value) => value + 1),
  };
}
export function ErrorMessage({ children }) {
  return children ? (
    <div role="alert" className="error-message">
      {children}
    </div>
  ) : null;
}
export function Loading() {
  return (
    <div className="loading" role="status">
      <LoaderCircle className="spin" size={20} /> Loading your finances…
    </div>
  );
}
export function Empty({ title = "A fresh start.", children, action }) {
  return (
    <div className="empty">
      <span className="empty-icon">
        <Wallet size={24} />
      </span>
      <h3>{title}</h3>
      <p>{children || "Your records will appear here as you add them."}</p>
      {action}
    </div>
  );
}
export function PageHead({ eyebrow, title, description, children }) {
  return (
    <header className="page-head">
      <div>
        <p className="eyebrow">{eyebrow || "YOUR PERSONAL WORKSPACE"}</p>
        <h1>{title}</h1>
        {description && <p className="muted">{description}</p>}
      </div>
      <div className="head-actions">{children}</div>
    </header>
  );
}
export function AddButton({ children, onClick }) {
  return (
    <button className="primary" onClick={onClick}>
      <Plus size={17} />
      {children}
    </button>
  );
}
export function Modal({ title, children, onClose }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className="modal"
      aria-labelledby="modal-title"
      onCancel={onClose}
    >
      <header>
        <h2 id="modal-title">{title}</h2>
        <button
          type="button"
          className="icon-button"
          aria-label="Close dialog"
          onClick={onClose}
        >
          <X size={20} />
        </button>
      </header>
      {children}
    </dialog>
  );
}
export function ConfirmDelete({ label, onConfirm, onClose }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <Modal title="Delete this record?" onClose={onClose}>
      <p className="muted">“{label}” will be permanently removed.</p>
      <ErrorMessage>{error}</ErrorMessage>
      <div className="form-actions">
        <button onClick={onClose}>Keep record</button>
        <button
          className="danger"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            try {
              await onConfirm();
              onClose();
            } catch (err) {
              setError(err.message);
            } finally {
              setBusy(false);
            }
          }}
        >
          {busy ? "Deleting…" : "Delete record"}
        </button>
      </div>
    </Modal>
  );
}
export function Field({ label, children, ...props }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children || <input {...props} />}
    </label>
  );
}
export function Pager({ page, setPage, count, size = 20 }) {
  return (
    <div className="pager">
      <button disabled={page === 0} onClick={() => setPage(page - 1)}>
        Previous
      </button>
      <span>Page {page + 1}</span>
      <button disabled={count < size} onClick={() => setPage(page + 1)}>
        Next
      </button>
    </div>
  );
}
