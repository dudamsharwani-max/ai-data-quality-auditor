"""
build_dashboard.py

Self-contained HTML dashboard summarizing the audit run: KPIs,
precision/recall, cost, and the issue-type breakdown. Reads whatever
is currently in data/ (dry-run or real) and clearly labels which one
it's showing -- this dashboard should never quietly imply a fixture
run is a real result.

Run after ai_audit.py and score_audit.py:
    python3 src/build_dashboard.py
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DASH_DIR = ROOT / "dashboard"
DASH_DIR.mkdir(exist_ok=True)

full = pd.read_csv(DATA / "nyc311_sample.csv")
ai_flags = pd.read_csv(DATA / "ai_flags.csv") if (DATA / "ai_flags.csv").exists() else pd.DataFrame()
scoring = pd.read_csv(DATA / "audit_scoring_summary.csv") if (DATA / "audit_scoring_summary.csv").exists() else pd.DataFrame()
meta = json.loads((DATA / "audit_run_metadata.json").read_text()) if (DATA / "audit_run_metadata.json").exists() else {}

kpis = {
    "Records audited": f"{meta.get('records_audited', len(full)):,}",
    "Issues flagged": f"{len(ai_flags):,}",
}
if not scoring.empty:
    row = scoring.iloc[0]
    kpis["Precision"] = f"{row['precision']:.1%}"
    kpis["Recall"] = f"{row['recall']:.1%}"
if meta.get("estimated_cost_usd") is not None:
    kpis["Est. API cost"] = f"${meta['estimated_cost_usd']:.4f}"

issue_type_counts = ai_flags["issue_type"].value_counts() if not ai_flags.empty else pd.Series(dtype=int)
confidence_vals = ai_flags["confidence"].dropna().tolist() if "confidence" in ai_flags.columns else []

confusion = {}
if not scoring.empty:
    row = scoring.iloc[0]
    tn = len(full) - row["true_positives"] - row["false_positives"] - row["false_negatives"]
    confusion = {
        "labels": ["True positives", "False positives", "False negatives", "True negatives"],
        "values": [int(row["true_positives"]), int(row["false_positives"]), int(row["false_negatives"]), int(tn)],
    }

DATA_JSON = json.dumps({
    "kpis": kpis,
    "mode": meta.get("mode", "unknown"),
    "issueTypes": {"labels": issue_type_counts.index.tolist(), "values": issue_type_counts.values.tolist()},
    "confidence": confidence_vals,
    "confusion": confusion,
})

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>AI Data Quality Audit Dashboard</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
  :root { --bg:#0f1420; --card:#171e2e; --border:#262f45; --text:#e8ecf5; --muted:#93a0bd;
          --accent:#5b8def; --good:#3ecf8e; --warn:#f5b942; --bad:#ef6461; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); padding:32px; }
  h1 { font-size:22px; margin:0 0 4px; }
  .subtitle { color:var(--muted); font-size:13px; margin-bottom:16px; }
  .mode-banner { border-radius:10px; padding:12px 20px; margin-bottom:24px; font-size:13px; }
  .mode-dry_run { background:rgba(245,185,66,.12); border:1px solid var(--warn); color:#ffd98a; }
  .mode-real_api { background:rgba(62,207,142,.12); border:1px solid var(--good); color:#bff2d9; }
  .kpi-row { display:flex; gap:16px; flex-wrap:wrap; margin-bottom: 28px; }
  .kpi-card { background: var(--card); border:1px solid var(--border); border-radius:10px; padding:18px 22px; min-width:160px; flex:1; }
  .kpi-label { font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }
  .kpi-value { font-size:26px; font-weight:600; margin-top:6px; }
  .grid { display:grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .panel { background: var(--card); border:1px solid var(--border); border-radius:10px; padding:20px; }
  .panel h2 { font-size:14px; margin:0 0 4px; }
  .panel .desc { font-size:12px; color:var(--muted); margin-bottom:14px; }
  canvas { max-height: 280px; }
  @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
</style>
</head>
<body>
  <h1>AI Data Quality Audit — Dashboard</h1>
  <div class="subtitle">Real NYC 311 service request data, audited for data quality issues.</div>
  <div id="modeBanner" class="mode-banner"></div>
  <div class="kpi-row" id="kpiRow"></div>
  <div class="grid">
    <div class="panel">
      <h2>Issue types flagged</h2>
      <div class="desc">What kinds of problems were found</div>
      <canvas id="issueChart"></canvas>
    </div>
    <div class="panel">
      <h2>Confusion breakdown</h2>
      <div class="desc">Scored against hand-verified ground truth</div>
      <canvas id="confusionChart"></canvas>
    </div>
  </div>

<script>
const DATA = __DATA_JSON__;

const modeText = {
  dry_run: "⚠ DRY RUN — these results are from a rule-based fixture standing in for the LLM, not a real model call. Not a genuine performance claim.",
  real_api: "✓ Real Claude API results (automated pipeline).",
  claude_direct: "✓ Real Claude judgment — reasoned through directly in a build session (no API key available yet), not a scripted fixture. The ai_audit.py pipeline is ready for real API calls once a key is added.",
  unknown: "No audit run found."
};
const banner = document.getElementById('modeBanner');
banner.className = 'mode-banner mode-' + DATA.mode;
banner.innerText = modeText[DATA.mode] || modeText.unknown;

document.getElementById('kpiRow').innerHTML = Object.entries(DATA.kpis).map(([label, value]) => `
  <div class="kpi-card">
    <div class="kpi-label">${label}</div>
    <div class="kpi-value">${value}</div>
  </div>
`).join('');

if (DATA.issueTypes.labels.length) {
  new Chart(document.getElementById('issueChart'), {
    type: 'bar',
    data: { labels: DATA.issueTypes.labels, datasets: [{ label: 'Records', data: DATA.issueTypes.values, backgroundColor: '#5b8def' }] },
    options: { indexAxis:'y', responsive:true, plugins:{legend:{display:false}}, scales:{ x:{ticks:{color:'#93a0bd'}}, y:{ticks:{color:'#93a0bd'}} } }
  });
}

if (DATA.confusion.labels) {
  new Chart(document.getElementById('confusionChart'), {
    type: 'doughnut',
    data: { labels: DATA.confusion.labels, datasets: [{ data: DATA.confusion.values, backgroundColor: ['#3ecf8e','#ef6461','#f5b942','#333c52'] }] },
    options: { responsive:true, plugins:{legend:{position:'right', labels:{color:'#e8ecf5'}}} }
  });
}
</script>
</body>
</html>
"""

html_out = HTML.replace("__DATA_JSON__", DATA_JSON)
(DASH_DIR / "index.html").write_text(html_out)
print(f"Wrote {DASH_DIR / 'index.html'}")
print(json.dumps(kpis, indent=2))
