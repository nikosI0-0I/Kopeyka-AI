import { useState } from "react";
import { useNavigate, useOutletContext } from "react-router-dom";
import { Pencil, Shield, Users } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth";
import {
  useData,
  PageHead,
  ErrorMessage,
  Loading,
  Modal,
  Field,
  Pager,
} from "../components";
export default function Admin() {
  const { user } = useAuth();
  const { selectWorkspace } = useOutletContext();
  const navigate = useNavigate();
  const [page, setPage] = useState(0);
  const users = useData("/admin/users?skip=" + page * 20 + "&limit=20");
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <>
      <PageHead
        eyebrow="ADMINISTRATION"
        title="People & workspaces."
        description="Manage account access and help every user stay in control."
      >
        <span className="quiet-badge">
          <Shield size={16} />
          Administrator
        </span>
      </PageHead>
      <ErrorMessage>{users.error}</ErrorMessage>
      <section className="panel">
        <div className="panel-head">
          <h2>
            <Users size={20} />
            User directory
          </h2>
        </div>
        {users.loading ? (
          <Loading />
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.data?.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <strong>{u.full_name}</strong>
                      {u.id === user.id && <small>You</small>}
                    </td>
                    <td>{u.email}</td>
                    <td>{u.role}</td>
                    <td>
                      <span
                        className={
                          "status-pill " + (u.is_active ? "active" : "")
                        }
                      >
                        {u.is_active ? "Active" : "Disabled"}
                      </span>
                    </td>
                    <td className="row-actions">
                      <button
                        onClick={() => {
                          selectWorkspace(u.id);
                          navigate("/transactions");
                        }}
                      >
                        Open workspace
                      </button>
                      <button
                        className="icon-button"
                        aria-label={"Edit " + u.full_name}
                        onClick={() => {
                          setEditing(u);
                          setError("");
                        }}
                      >
                        <Pencil size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pager page={page} setPage={setPage} count={users.data?.length || 0} />
      </section>
      {editing && (
        <Modal title="Edit user account" onClose={() => setEditing(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              setError("");
              const values = Object.fromEntries(new FormData(e.currentTarget));
              const body = { full_name: values.full_name };
              if (editing.id !== user.id) {
                body.role = values.role;
                body.is_active = values.is_active === "true";
              }
              try {
                await api("/admin/users/" + editing.id, {
                  method: "PATCH",
                  body,
                });
                users.reload();
                setEditing(null);
              } catch (err) {
                setError(err.message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <Field
              label="Full name"
              name="full_name"
              required
              minLength={2}
              maxLength={100}
              defaultValue={editing.full_name}
            />
            <Field label="Role">
              <select
                name="role"
                defaultValue={editing.role}
                disabled={editing.id === user.id}
              >
                <option value="user">User</option>
                <option value="admin">Administrator</option>
              </select>
            </Field>
            <Field label="Account status">
              <select
                name="is_active"
                defaultValue={String(editing.is_active)}
                disabled={editing.id === user.id}
              >
                <option value="true">Active</option>
                <option value="false">Disabled</option>
              </select>
            </Field>
            <p className="muted">
              Disabling an account or changing its role ends its active
              sessions. Financial records are preserved.
            </p>
            <ErrorMessage>{error}</ErrorMessage>
            <div className="form-actions">
              <button type="button" onClick={() => setEditing(null)}>
                Cancel
              </button>
              <button className="primary" disabled={busy}>
                {busy ? "Saving…" : "Save changes"}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
