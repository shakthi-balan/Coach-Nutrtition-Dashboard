import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { apiUpload } from "../api/client.js";

const s = {
  page: { fontFamily: "system-ui, sans-serif", maxWidth: 800, margin: "0 auto", padding: "2rem" },
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 32 },
  title: { fontSize: 24, fontWeight: 700, color: "#1a1a2e" },
  logoutBtn: {
    padding: "8px 16px", background: "transparent", border: "1px solid #d0d5dd",
    borderRadius: 8, cursor: "pointer", fontSize: 13, color: "#444",
  },
  greeting: { fontSize: 16, color: "#555", marginBottom: 24 },
  card: {
    background: "#fff", borderRadius: 12, padding: "1.5rem",
    boxShadow: "0 2px 12px rgba(0,0,0,0.07)", marginBottom: 16,
  },
  cardTitle: { fontSize: 16, fontWeight: 600, marginBottom: 8, color: "#1a1a2e" },
  link: {
    display: "inline-block", padding: "10px 20px", background: "#1976d2",
    color: "#fff", textDecoration: "none", borderRadius: 8, fontSize: 14, fontWeight: 600,
  },
  badge: {
    display: "inline-block", padding: "2px 10px", borderRadius: 20, fontSize: 12,
    fontWeight: 600, marginLeft: 8, background: "#e3f2fd", color: "#1565c0",
  },
  uploadBtn: {
    padding: "9px 18px", background: "#2e7d32", color: "#fff", border: "none",
    borderRadius: 8, cursor: "pointer", fontSize: 13, fontWeight: 600,
  },
  msg: { fontSize: 13, marginTop: 8, color: "#555" },
};

export default function Home() {
  const { user, logout } = useAuth();
  const [file, setFile] = useState(null);
  const [uploadMsg, setUploadMsg] = useState("");

  async function handleUpload(e) {
    e.preventDefault();
    if (!file) return;
    setUploadMsg("Uploading…");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const result = await apiUpload("/clients/import", fd);
      setUploadMsg(`✓ Imported ${result.imported} clients`);
      setFile(null);
    } catch (err) {
      setUploadMsg(`Error: ${err.message}`);
    }
  }

  return (
    <div style={s.page}>
      <div style={s.header}>
        <div>
          <h1 style={s.title}>
            Nutrition Coach
            <span style={s.badge}>{user?.role}</span>
          </h1>
        </div>
        <button style={s.logoutBtn} onClick={logout}>Sign out</button>
      </div>

      <p style={s.greeting}>Welcome back, {user?.name}.</p>

      <div style={s.card}>
        <div style={s.cardTitle}>Clients</div>
        <p style={{ fontSize: 14, color: "#666", marginBottom: 12 }}>
          {user?.role === "admin" ? "View and manage all clients." : "View your assigned clients."}
        </p>
        <Link to="/clients" style={s.link}>View Clients →</Link>
      </div>

      {user?.role === "admin" && (
        <div style={s.card}>
          <div style={s.cardTitle}>Staff Accounts</div>
          <p style={{ fontSize: 14, color: "#666", marginBottom: 12 }}>
            Create admin/coach accounts and assign clients to coaches.
          </p>
          <Link to="/users" style={s.link}>Manage Users →</Link>
        </div>
      )}

      {user?.role === "admin" && (
        <div style={s.card}>
          <div style={s.cardTitle}>Import Clients (CSV)</div>
          <p style={{ fontSize: 13, color: "#666", marginBottom: 12 }}>
            Upload an onboarding CSV to add or update client profiles.
            Headers: first_name, last_name, email, height_cm, weight_kg, diet_type, meals_per_day, goal, medical_condition
          </p>
          <form onSubmit={handleUpload} style={{ display: "flex", gap: 10, alignItems: "center" }}>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => { setFile(e.target.files[0]); setUploadMsg(""); }}
              style={{ fontSize: 13 }}
            />
            <button style={s.uploadBtn} type="submit" disabled={!file}>Upload</button>
          </form>
          {uploadMsg && <p style={s.msg}>{uploadMsg}</p>}
        </div>
      )}
    </div>
  );
}
