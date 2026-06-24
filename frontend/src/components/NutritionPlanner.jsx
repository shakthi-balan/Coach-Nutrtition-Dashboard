import { useState } from "react";
import { apiPost, apiDownload } from "../api/client.js";

const s = {
  section: {
    background: "#fff", borderRadius: 12, padding: "1.5rem",
    boxShadow: "0 2px 12px rgba(0,0,0,0.07)", marginBottom: 24,
  },
  sectionTitle: { fontSize: 16, fontWeight: 700, marginBottom: 16, color: "#1a1a2e" },
  macroGrid: { display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 10, marginBottom: 20 },
  macroCard: (color) => ({
    background: color + "18", borderRadius: 8, padding: "10px 12px",
    borderLeft: `3px solid ${color}`,
  }),
  macroLabel: { fontSize: 11, fontWeight: 700, color: "#888", textTransform: "uppercase", marginBottom: 2 },
  macroValue: { fontSize: 20, fontWeight: 700 },
  macroUnit: { fontSize: 12, color: "#888" },
  macroInput: {
    width: "100%", fontSize: 20, fontWeight: 700, border: "none", background: "transparent",
    padding: 0, marginRight: 4,
  },
  macroHint: { fontSize: 11, color: "#aaa", marginTop: 2 },
  exportBtn: {
    padding: "10px 18px", background: "#2e7d32", color: "#fff", border: "none",
    borderRadius: 8, cursor: "pointer", fontWeight: 600, fontSize: 14,
  },
  row: { display: "flex", gap: 10, alignItems: "center", marginBottom: 16 },
  label: { fontSize: 13, fontWeight: 600, color: "#444", whiteSpace: "nowrap" },
  input: {
    width: 120, padding: "8px 10px", borderRadius: 8, border: "1px solid #d0d5dd",
    fontSize: 14,
  },
  generateBtn: {
    padding: "10px 22px", background: "#1976d2", color: "#fff", border: "none",
    borderRadius: 8, cursor: "pointer", fontWeight: 600, fontSize: 14,
  },
  planBox: {
    background: "#f9fafb", border: "1px solid #e0e0e0", borderRadius: 8,
    padding: "1rem 1.2rem", whiteSpace: "pre-wrap", fontSize: 13.5,
    lineHeight: 1.7, fontFamily: "system-ui, sans-serif", maxHeight: 520, overflowY: "auto",
    marginTop: 16,
  },
  historyItem: {
    padding: "10px 14px", borderRadius: 8, border: "1px solid #e0e0e0",
    cursor: "pointer", marginBottom: 8, background: "#fff",
  },
  historyDate: { fontSize: 12, color: "#888" },
  historyMacros: { fontSize: 13, color: "#333", marginTop: 2 },
  error: { color: "#c62828", fontSize: 13, marginTop: 8 },
};

// Computes auto-suggested macros, then lets any of the four be manually
// overridden — overridden fields are taken as-is, the rest stay derived.
function computeMacros(client, overrides) {
  const w = client?.weight_kg || 70;
  const goal = (client?.goal || "").toLowerCase();
  let cal = overrides.cal ? parseFloat(overrides.cal) : 0;
  if (!cal) {
    if (goal.includes("loss") || goal.includes("cut") || goal.includes("lean")) cal = w * 30;
    else if (goal.includes("muscle") || goal.includes("gain") || goal.includes("bulk")) cal = w * 40;
    else cal = w * 35;
  }
  const protein = overrides.protein ? parseFloat(overrides.protein) : w * 2;
  const fat = overrides.fat ? parseFloat(overrides.fat) : (cal * 0.25) / 9;
  const carb = overrides.carb ? parseFloat(overrides.carb) : Math.max((cal - protein * 4 - fat * 9) / 4, 0);
  return {
    cal: Math.round(cal),
    protein: Math.round(protein),
    fat: Math.round(fat),
    carb: Math.round(carb),
  };
}

export default function NutritionPlanner({ client, plans, onNewPlan }) {
  const [calOverride, setCalOverride] = useState("");
  const [proteinOverride, setProteinOverride] = useState("");
  const [carbOverride, setCarbOverride] = useState("");
  const [fatOverride, setFatOverride] = useState("");
  const [generating, setGenerating] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const [selectedPlan, setSelectedPlan] = useState(plans[0] || null);

  const macros = computeMacros(client, {
    cal: calOverride, protein: proteinOverride, carb: carbOverride, fat: fatOverride,
  });

  async function handleGenerate() {
    setError("");
    setGenerating(true);
    try {
      const body = { week_no: 1 };
      if (calOverride) body.cal_override = parseFloat(calOverride);
      if (proteinOverride) body.protein_override = parseFloat(proteinOverride);
      if (carbOverride) body.carb_override = parseFloat(carbOverride);
      if (fatOverride) body.fat_override = parseFloat(fatOverride);
      const plan = await apiPost(`/clients/${client.id}/generate-plan`, body);
      onNewPlan(plan);
      setSelectedPlan(plan);
    } catch (err) {
      setError(err.message);
    } finally {
      setGenerating(false);
    }
  }

  async function handleExport(plan) {
    setError("");
    setExporting(true);
    try {
      await apiDownload(
        `/plans/${plan.id}/export-excel`,
        `${client.first_name}_${client.last_name}_plan_week${plan.week_no}.xlsx`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setExporting(false);
    }
  }

  const displayPlan = selectedPlan || plans[0];

  const macroFields = [
    { key: "cal", label: "Calories", value: macros.cal, unit: "kcal", color: "#f57c00", override: calOverride, setOverride: setCalOverride },
    { key: "protein", label: "Protein", value: macros.protein, unit: "g", color: "#1976d2", override: proteinOverride, setOverride: setProteinOverride },
    { key: "carb", label: "Carbs", value: macros.carb, unit: "g", color: "#388e3c", override: carbOverride, setOverride: setCarbOverride },
    { key: "fat", label: "Fat", value: macros.fat, unit: "g", color: "#7b1fa2", override: fatOverride, setOverride: setFatOverride },
  ];

  return (
    <>
      <div style={s.section}>
        <div style={s.sectionTitle}>Generate Nutrition Plan</div>

        <div style={s.macroGrid}>
          {macroFields.map((m) => (
            <div key={m.label} style={s.macroCard(m.color)}>
              <div style={s.macroLabel}>{m.label}</div>
              <div style={s.macroValue}>
                <input
                  style={s.macroInput}
                  type="number"
                  value={m.override}
                  placeholder={String(m.value)}
                  onChange={(e) => m.setOverride(e.target.value)}
                />
                <span style={s.macroUnit}>{m.unit}</span>
              </div>
              <div style={s.macroHint}>{m.override ? "manual" : "auto"}</div>
            </div>
          ))}
        </div>

        <div style={s.row}>
          <span style={{ ...s.label, fontWeight: 400, color: "#888" }}>
            Click any macro value above to override it — blank fields stay auto-calculated.
          </span>
        </div>

        <div style={s.row}>
          <button
            style={{ ...s.generateBtn, opacity: generating ? 0.7 : 1 }}
            onClick={handleGenerate}
            disabled={generating}
          >
            {generating ? "Generating…" : "Generate Plan"}
          </button>
        </div>

        {error && <div style={s.error}>{error}</div>}
      </div>

      {plans.length > 0 && (
        <div style={s.section}>
          <div style={s.sectionTitle}>Plan History ({plans.length})</div>

          {plans.map((p) => (
            <div
              key={p.id}
              style={{
                ...s.historyItem,
                background: displayPlan?.id === p.id ? "#e3f2fd" : "#fff",
                borderColor: displayPlan?.id === p.id ? "#1976d2" : "#e0e0e0",
              }}
              onClick={() => setSelectedPlan(p)}
            >
              <div style={s.historyDate}>
                {new Date(p.created_at).toLocaleString()} — Week {p.week_no}
              </div>
              <div style={s.historyMacros}>
                {p.cal_target} kcal · {p.protein_g}g protein · {p.carb_g}g carbs · {p.fat_g}g fat
              </div>
            </div>
          ))}

          {displayPlan && (
            <>
              <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 12 }}>
                <button
                  style={{ ...s.exportBtn, opacity: exporting ? 0.7 : 1 }}
                  onClick={() => handleExport(displayPlan)}
                  disabled={exporting}
                >
                  {exporting ? "Exporting…" : "Export as Excel"}
                </button>
              </div>
              <div style={s.planBox}>{displayPlan.plan_text}</div>
            </>
          )}
        </div>
      )}
    </>
  );
}
