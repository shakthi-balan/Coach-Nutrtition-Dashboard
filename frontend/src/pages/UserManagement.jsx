import { Fragment, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { apiGet, apiPost, apiPatch, apiDelete } from "../api/client.js";

const s = {
  page: { fontFamily: "system-ui, sans-serif", maxWidth: 960, margin: "0 auto", padding: "2rem" },
  nav: { display: "flex", alignItems: "center", gap: 16, marginBottom: 24 },
  backLink: { color: "#1976d2", textDecoration: "none", fontSize: 14 },
  title: { fontSize: 22, fontWeight: 700, color: "#1a1a2e" },
  section: {
    background: "#fff", borderRadius: 12, padding: "1.5rem",
    boxShadow: "0 2px 12px rgba(0,0,0,0.07)", marginBottom: 24,
  },
  sectionTitle: { fontSize: 16, fontWeight: 700, marginBottom: 16, color: "#1a1a2e" },
  form: { display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" },
  input: {
    padding: "8px 10px", borderRadius: 8, border: "1px solid #d0d5dd", fontSize: 14, minWidth: 160,
  },
  select: {
    padding: "8px 10px", borderRadius: 8, border: "1px solid #d0d5dd", fontSize: 14,
  },
  primaryBtn: {
    padding: "9px 18px", background: "#1976d2", color: "#fff", border: "none",
    borderRadius: 8, cursor: "pointer", fontWeight: 600, fontSize: 14,
  },
  secondaryBtn: {
    padding: "6px 12px", background: "transparent", border: "1px solid #d0d5dd",
    borderRadius: 8, cursor: "pointer", fontSize: 13, color: "#444",
  },
  dangerBtn: {
    padding: "6px 12px", background: "transparent", border: "1px solid #ef9a9a",
    borderRadius: 8, cursor: "pointer", fontSize: 13, color: "#c62828",
  },
  table: { width: "100%", borderCollapse: "collapse" },
  th: {
    textAlign: "left", padding: "10px 12px", fontSize: 12, fontWeight: 700,
    color: "#888", borderBottom: "2px solid #eee", textTransform: "uppercase", letterSpacing: "0.05em",
  },
  td: { padding: "10px 12px", fontSize: 14, borderBottom: "1px solid #f0f0f0", color: "#333" },
  badge: (active) => ({
    display: "inline-block", padding: "2px 10px", borderRadius: 12, fontSize: 12, fontWeight: 600,
    background: active ? "#e8f5e9" : "#fdecea", color: active ? "#2e7d32" : "#c62828",
  }),
  error: { color: "#c62828", fontSize: 13, marginTop: 8 },
  msg: { color: "#2e7d32", fontSize: 13, marginTop: 8 },
  panel: { background: "#f9fafb", border: "1px solid #e0e0e0", borderRadius: 8, padding: 14, marginTop: 8 },
  clientRow: { display: "flex", alignItems: "center", justifyContent: "space-between", padding: "6px 0", fontSize: 13 },
};

export default function UserManagement() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const [users, setUsers] = useState([]);
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const [form, setForm] = useState({ name: "", email: "", password: "", role: "junior" });
  const [creating, setCreating] = useState(false);

  const [expandedCoach, setExpandedCoach] = useState(null);
  const [assignedByCoach, setAssignedByCoach] = useState({});

  function handleAuthError(e) {
    if (e.message === "UNAUTHORIZED") { logout(); navigate("/login"); }
    else setError(e.message);
  }

  function loadUsers() {
    return apiGet("/users").then(setUsers).catch(handleAuthError);
  }

  useEffect(() => {
    Promise.all([apiGet("/users"), apiGet("/clients")])
      .then(([u, c]) => { setUsers(u); setClients(c); })
      .catch(handleAuthError)
      .finally(() => setLoading(false));
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError(""); setMsg("");
    setCreating(true);
    try {
      await apiPost("/users", form);
      setForm({ name: "", email: "", password: "", role: "junior" });
      setMsg("✓ Account created");
      await loadUsers();
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function toggleActive(user) {
    setError(""); setMsg("");
    try {
      await apiPatch(`/users/${user.id}`, { is_active: !user.is_active });
      await loadUsers();
    } catch (err) {
      setError(err.message);
    }
  }

  async function changeRole(user, role) {
    setError(""); setMsg("");
    try {
      await apiPatch(`/users/${user.id}`, { role });
      await loadUsers();
    } catch (err) {
      setError(err.message);
    }
  }

  async function toggleClientPanel(user) {
    if (expandedCoach === user.id) {
      setExpandedCoach(null);
      return;
    }
    setExpandedCoach(user.id);
    if (!assignedByCoach[user.id]) {
      try {
        const assigned = await apiGet(`/users/${user.id}/clients`);
        setAssignedByCoach((prev) => ({ ...prev, [user.id]: assigned.map((c) => c.id) }));
      } catch (err) {
        handleAuthError(err);
      }
    }
  }

  async function toggleClientAssignment(coach, client, isAssigned) {
    setError("");
    try {
      if (isAssigned) {
        await apiDelete(`/clients/${client.id}/assign/${coach.id}`);
      } else {
        await apiPost(`/clients/${client.id}/assign`, { coach_id: coach.id });
      }
      setAssignedByCoach((prev) => ({
        ...prev,
        [coach.id]: isAssigned
          ? prev[coach.id].filter((id) => id !== client.id)
          : [...(prev[coach.id] || []), client.id],
      }));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div style={s.page}>
      <div style={s.nav}>
        <Link to="/" style={s.backLink}>← Home</Link>
        <h1 style={s.title}>Manage Users</h1>
      </div>

      <div style={s.section}>
        <div style={s.sectionTitle}>Create Admin or Coach Account</div>
        <form style={s.form} onSubmit={handleCreate}>
          <input
            style={s.input} placeholder="Full name" required
            value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
          <input
            style={s.input} placeholder="Email" type="email" required
            value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
          <input
            style={s.input} placeholder="Password" type="password" required
            value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
          <select
            style={s.select} value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
          >
            <option value="junior">Coach (junior)</option>
            <option value="admin">Admin</option>
          </select>
          <button style={{ ...s.primaryBtn, opacity: creating ? 0.7 : 1 }} type="submit" disabled={creating}>
            {creating ? "Creating…" : "Create Account"}
          </button>
        </form>
        {error && <div style={s.error}>{error}</div>}
        {msg && <div style={s.msg}>{msg}</div>}
      </div>

      <div style={s.section}>
        <div style={s.sectionTitle}>Staff Accounts ({users.length})</div>
        {loading ? (
          <p style={{ color: "#888" }}>Loading…</p>
        ) : (
          <table style={s.table}>
            <thead>
              <tr>
                <th style={s.th}>Name</th>
                <th style={s.th}>Email</th>
                <th style={s.th}>Role</th>
                <th style={s.th}>Status</th>
                <th style={s.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <Fragment key={u.id}>
                  <tr>
                    <td style={s.td}>{u.name}</td>
                    <td style={s.td}>{u.email}</td>
                    <td style={s.td}>
                      <select style={s.select} value={u.role} onChange={(e) => changeRole(u, e.target.value)}>
                        <option value="junior">junior</option>
                        <option value="admin">admin</option>
                      </select>
                    </td>
                    <td style={s.td}><span style={s.badge(u.is_active)}>{u.is_active ? "Active" : "Inactive"}</span></td>
                    <td style={s.td}>
                      <div style={{ display: "flex", gap: 8 }}>
                        {u.role === "junior" && (
                          <button style={s.secondaryBtn} onClick={() => toggleClientPanel(u)}>
                            {expandedCoach === u.id ? "Hide clients" : "Manage clients"}
                          </button>
                        )}
                        <button
                          style={u.is_active ? s.dangerBtn : s.secondaryBtn}
                          onClick={() => toggleActive(u)}
                        >
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </button>
                      </div>
                    </td>
                  </tr>
                  {expandedCoach === u.id && (
                    <tr>
                      <td style={s.td} colSpan={5}>
                        <div style={s.panel}>
                          <strong style={{ fontSize: 13 }}>Assigned clients</strong>
                          {clients.length === 0 ? (
                            <p style={{ fontSize: 13, color: "#888" }}>No clients in the system yet.</p>
                          ) : (
                            clients.map((c) => {
                              const isAssigned = (assignedByCoach[u.id] || []).includes(c.id);
                              return (
                                <div key={c.id} style={s.clientRow}>
                                  <span>{c.first_name} {c.last_name} {c.email ? `(${c.email})` : ""}</span>
                                  <button
                                    style={isAssigned ? s.dangerBtn : s.secondaryBtn}
                                    onClick={() => toggleClientAssignment(u, c, isAssigned)}
                                  >
                                    {isAssigned ? "Unassign" : "Assign"}
                                  </button>
                                </div>
                              );
                            })
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
