import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { apiGet } from "../api/client.js";

const s = {
  page: { fontFamily: "system-ui, sans-serif", maxWidth: 900, margin: "0 auto", padding: "2rem" },
  nav: { display: "flex", alignItems: "center", gap: 16, marginBottom: 28 },
  backLink: { color: "#1976d2", textDecoration: "none", fontSize: 14 },
  title: { fontSize: 22, fontWeight: 700, color: "#1a1a2e" },
  search: {
    width: "100%", padding: "10px 14px", borderRadius: 8, border: "1px solid #d0d5dd",
    fontSize: 14, marginBottom: 20, boxSizing: "border-box",
  },
  table: { width: "100%", borderCollapse: "collapse" },
  th: {
    textAlign: "left", padding: "10px 14px", fontSize: 12, fontWeight: 700,
    color: "#888", borderBottom: "2px solid #eee", textTransform: "uppercase", letterSpacing: "0.05em",
  },
  td: { padding: "12px 14px", fontSize: 14, borderBottom: "1px solid #f0f0f0", color: "#333" },
  row: { cursor: "pointer" },
  badge: (goal) => ({
    display: "inline-block", padding: "2px 8px", borderRadius: 12, fontSize: 12,
    background: goal?.includes("loss") ? "#fff3e0" : goal?.includes("muscle") ? "#e8f5e9" : "#e3f2fd",
    color: goal?.includes("loss") ? "#e65100" : goal?.includes("muscle") ? "#2e7d32" : "#1565c0",
  }),
  empty: { textAlign: "center", color: "#888", padding: "3rem", fontSize: 15 },
};

export default function ClientList() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [clients, setClients] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    apiGet("/clients")
      .then(setClients)
      .catch((e) => {
        if (e.message === "UNAUTHORIZED") { logout(); navigate("/login"); }
        else setError(e.message);
      })
      .finally(() => setLoading(false));
  }, []);

  const filtered = clients.filter((c) => {
    const q = search.toLowerCase();
    return (
      c.first_name.toLowerCase().includes(q) ||
      c.last_name.toLowerCase().includes(q) ||
      (c.email || "").toLowerCase().includes(q)
    );
  });

  return (
    <div style={s.page}>
      <div style={s.nav}>
        <Link to="/" style={s.backLink}>← Home</Link>
        <h1 style={s.title}>Clients</h1>
      </div>

      <input
        style={s.search}
        type="search"
        placeholder="Search by name or email…"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />

      {loading && <p style={{ color: "#888" }}>Loading…</p>}
      {error && <p style={{ color: "#c62828" }}>{error}</p>}

      {!loading && !error && (
        filtered.length === 0 ? (
          <p style={s.empty}>No clients found.</p>
        ) : (
          <table style={s.table}>
            <thead>
              <tr>
                <th style={s.th}>Name</th>
                <th style={s.th}>Email</th>
                <th style={s.th}>Weight</th>
                <th style={s.th}>Goal</th>
                <th style={s.th}>Diet</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((c) => (
                <tr
                  key={c.id}
                  style={s.row}
                  onClick={() => navigate(`/clients/${c.id}`)}
                  onMouseEnter={(e) => (e.currentTarget.style.background = "#f9fafb")}
                  onMouseLeave={(e) => (e.currentTarget.style.background = "")}
                >
                  <td style={s.td}><strong>{c.first_name} {c.last_name}</strong></td>
                  <td style={s.td}>{c.email || "—"}</td>
                  <td style={s.td}>{c.weight_kg ? `${c.weight_kg} kg` : "—"}</td>
                  <td style={s.td}><span style={s.badge(c.goal)}>{c.goal || "—"}</span></td>
                  <td style={s.td}>{c.diet_type || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )
      )}
    </div>
  );
}
