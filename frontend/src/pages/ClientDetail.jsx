import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { apiGet } from "../api/client.js";
import NutritionPlanner from "../components/NutritionPlanner.jsx";

const s = {
  page: { fontFamily: "system-ui, sans-serif", maxWidth: 960, margin: "0 auto", padding: "2rem" },
  nav: { display: "flex", alignItems: "center", gap: 16, marginBottom: 24 },
  backLink: { color: "#1976d2", textDecoration: "none", fontSize: 14 },
  name: { fontSize: 24, fontWeight: 700, color: "#1a1a2e" },
  sub: { color: "#666", marginBottom: 20, marginTop: -14, fontSize: 14 },
  sectionTitle: { fontSize: 13, fontWeight: 700, color: "#aaa", textTransform: "uppercase", letterSpacing: "0.07em", marginBottom: 10, marginTop: 24 },
  grid: { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: 12, marginBottom: 4 },
  infoCard: {
    background: "#fff", borderRadius: 10, padding: "10px 14px",
    boxShadow: "0 1px 6px rgba(0,0,0,0.06)",
  },
  infoLabel: { fontSize: 11, fontWeight: 700, color: "#aaa", textTransform: "uppercase", letterSpacing: "0.07em", marginBottom: 3 },
  infoValue: { fontSize: 16, fontWeight: 600, color: "#1a1a2e" },
  intakeGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))", gap: 10, marginBottom: 4 },
  intakeItem: {
    background: "#fff", borderRadius: 8, padding: "10px 14px",
    boxShadow: "0 1px 4px rgba(0,0,0,0.05)", fontSize: 13,
  },
  intakeKey: { fontWeight: 600, color: "#555", marginBottom: 2 },
  intakeVal: { color: "#333", lineHeight: 1.5 },
};

// Intake fields worth showing in the UI (label → intake JSON key)
const INTAKE_DISPLAY = [
  ["Fitness Level", "fitness_level"],
  ["Training Days/Week", "training_days_per_week"],
  ["Workout Location", "workout_location"],
  ["Workout Time", "workout_time"],
  ["Preferred Training", "preferred_training"],
  ["Food Allergies", "food_allergies"],
  ["Protein Sources", "protein_sources"],
  ["Common Foods", "common_foods"],
  ["Disliked Foods", "disliked_foods"],
  ["Supplements", "supplements"],
  ["Sleep", "sleep"],
  ["Stress Level", "stress_level"],
  ["Current Injuries", "current_injuries"],
  ["Medications", "medications"],
  ["Water Intake", "water_intake_litres"],
  ["Caffeine Intake", "caffeine_intake"],
  ["Age", "age"],
  ["Gender", "gender"],
  ["City", "city"],
  ["Occupation", "occupation"],
  ["Target Weight", "target_weight"],
  ["Discipline Score", "discipline_score"],
  ["Motivation Score", "motivation_score"],
];

export default function ClientDetail() {
  const { clientId } = useParams();
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [client, setClient] = useState(null);
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showAllIntake, setShowAllIntake] = useState(false);

  useEffect(() => {
    Promise.all([apiGet(`/clients/${clientId}`), apiGet(`/clients/${clientId}/plans`)])
      .then(([c, p]) => { setClient(c); setPlans(p); })
      .catch((e) => {
        if (e.message === "UNAUTHORIZED") { logout(); navigate("/login"); }
        else setError(e.message);
      })
      .finally(() => setLoading(false));
  }, [clientId]);

  if (loading) return <div style={{ padding: "2rem", color: "#888" }}>Loading…</div>;
  if (error) return <div style={{ padding: "2rem", color: "#c62828" }}>{error}</div>;
  if (!client) return null;

  const coreItems = [
    { label: "Height", value: client.height_cm ? `${client.height_cm} cm` : "—" },
    { label: "Weight", value: client.weight_kg ? `${client.weight_kg} kg` : "—" },
    { label: "Goal", value: client.goal ? client.goal.slice(0, 60) + (client.goal.length > 60 ? "…" : "") : "—" },
    { label: "Diet", value: client.diet_type || "—" },
    { label: "Meals/day", value: client.meals_per_day || "—" },
    { label: "Medical", value: client.medical_condition || "None" },
  ];

  const intake = client.intake || {};
  const intakeEntries = INTAKE_DISPLAY.filter(([, key]) => intake[key]);
  const visibleIntake = showAllIntake ? intakeEntries : intakeEntries.slice(0, 8);

  return (
    <div style={s.page}>
      <div style={s.nav}>
        <Link to="/clients" style={s.backLink}>← Clients</Link>
        <h1 style={s.name}>{client.first_name} {client.last_name}</h1>
      </div>

      {(client.email || intake.city) && (
        <p style={s.sub}>
          {[client.email, intake.city, intake.country].filter(Boolean).join(" · ")}
        </p>
      )}

      <div style={s.sectionTitle}>Profile</div>
      <div style={s.grid}>
        {coreItems.map((item) => (
          <div key={item.label} style={s.infoCard}>
            <div style={s.infoLabel}>{item.label}</div>
            <div style={s.infoValue}>{item.value}</div>
          </div>
        ))}
      </div>

      {intakeEntries.length > 0 && (
        <>
          <div style={s.sectionTitle}>Onboarding Details</div>
          <div style={s.intakeGrid}>
            {visibleIntake.map(([label, key]) => (
              <div key={key} style={s.intakeItem}>
                <div style={s.intakeKey}>{label}</div>
                <div style={s.intakeVal}>{String(intake[key]).slice(0, 200)}</div>
              </div>
            ))}
          </div>
          {intakeEntries.length > 8 && (
            <button
              onClick={() => setShowAllIntake(!showAllIntake)}
              style={{ fontSize: 13, color: "#1976d2", background: "none", border: "none", cursor: "pointer", padding: "4px 0", marginBottom: 8 }}
            >
              {showAllIntake ? "Show less ↑" : `Show ${intakeEntries.length - 8} more ↓`}
            </button>
          )}
        </>
      )}

      {client.goal && client.goal.length > 60 && (
        <>
          <div style={s.sectionTitle}>Full Goal Statement</div>
          <div style={{ background: "#fff", borderRadius: 8, padding: "12px 16px", fontSize: 14, lineHeight: 1.7, color: "#333", marginBottom: 8, boxShadow: "0 1px 4px rgba(0,0,0,0.05)", whiteSpace: "pre-wrap" }}>
            {client.goal}
          </div>
        </>
      )}

      <NutritionPlanner client={client} plans={plans} onNewPlan={(p) => setPlans((prev) => [p, ...prev])} />
    </div>
  );
}
