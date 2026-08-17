"""
build_review_ui.py

Self-contained HTML review tool -- the human-in-the-loop layer. Two
queues:
  1. AI-flagged records: what the model (or dry-run fixture) flagged,
     shown next to the actual record so a reviewer can Confirm/Reject.
  2. Ambiguous near-duplicates: the 86 same-address-same-type-within-
     30-minutes candidates that build_ground_truth.py deliberately did
     NOT count as issues (most are legitimate repeat complaints, not
     data errors) -- good material for practicing the actual judgment
     call this tool can't make on its own.

Run after ai_audit.py:
    python3 src/build_review_ui.py
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_DIR = ROOT / "review_tool"
OUT_DIR.mkdir(exist_ok=True)

full = pd.read_csv(DATA / "nyc311_sample.csv").set_index("unique_key")
ai_flags = pd.read_csv(DATA / "ai_flags.csv") if (DATA / "ai_flags.csv").exists() else pd.DataFrame()
ambiguous = pd.read_csv(DATA / "ambiguous_candidates.csv") if (DATA / "ambiguous_candidates.csv").exists() else pd.DataFrame()

mode = "unknown"
meta_path = DATA / "audit_run_metadata.json"
if meta_path.exists():
    mode = json.loads(meta_path.read_text()).get("mode", "unknown")

flag_records = []
for i, row in ai_flags.iterrows():
    key = int(row["unique_key"])
    if key not in full.index:
        continue
    rec = full.loc[key]
    flag_records.append({
        "id": f"flag-{i}",
        "kind": "ai_flag",
        "unique_key": key,
        "issue_type": row["issue_type"],
        "confidence": row.get("confidence"),
        "reasoning": row.get("reasoning"),
        "complaint_type": rec["complaint_type"],
        "descriptor": rec["descriptor"] if pd.notna(rec["descriptor"]) else "(blank)",
        "address": rec["incident_address"] if pd.notna(rec["incident_address"]) else "(blank)",
        "city": rec["city"] if pd.notna(rec["city"]) else "(blank)",
        "borough": rec["borough"],
        "zip": rec["incident_zip"] if pd.notna(rec["incident_zip"]) else "(blank)",
        "status": rec["status"],
        "resolution": rec["resolution_description"] if pd.notna(rec["resolution_description"]) else "(none yet)",
    })

ambig_records = []
for i, row in ambiguous.iterrows():
    ambig_records.append({
        "id": f"ambig-{i}",
        "kind": "ambiguous",
        "unique_key": f"{row['unique_key_a']} & {row['unique_key_b']}",
        "issue_type": "candidate_duplicate",
        "confidence": None,
        "reasoning": row["note"],
        "complaint_type": row["complaint_type"],
        "descriptor": "",
        "address": row["incident_address"],
        "city": "",
        "borough": "",
        "zip": "",
        "status": f"{row['seconds_apart']:.0f} seconds apart",
        "resolution": "",
    })

records = flag_records + ambig_records
DATA_JSON = json.dumps(records)

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Data Quality Audit Review Queue</title>
<style>
  :root { --bg:#0f1420; --card:#171e2e; --border:#262f45; --text:#e8ecf5; --muted:#93a0bd;
          --accent:#5b8def; --good:#3ecf8e; --warn:#f5b942; --bad:#ef6461; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); padding:32px; }
  h1 { font-size:20px; margin:0 0 4px; }
  .subtitle { color:var(--muted); font-size:13px; margin-bottom:12px; }
  .mode-banner { max-width:640px; margin:0 auto 20px; padding:10px 16px; border-radius:8px; font-size:12px; text-align:center; }
  .mode-dry_run { background:rgba(245,185,66,.15); border:1px solid var(--warn); color:#ffd98a; }
  .mode-real_api { background:rgba(62,207,142,.15); border:1px solid var(--good); color:#bff2d9; }
  .filters { max-width:640px; margin:0 auto 16px; display:flex; gap:8px; }
  .filter-btn { background:var(--card); border:1px solid var(--border); color:var(--muted); padding:6px 14px; border-radius:20px; font-size:12px; cursor:pointer; }
  .filter-btn.active { background:var(--accent); color:#fff; border-color:var(--accent); }
  .progress-wrap { max-width:640px; margin:0 auto 20px; background:var(--card); border:1px solid var(--border); border-radius:8px; padding:12px 16px; display:flex; justify-content:space-between; align-items:center; font-size:13px; }
  .progress-bar { flex:1; height:6px; background:#262f45; border-radius:3px; margin:0 16px; overflow:hidden; }
  .progress-fill { height:100%; background:var(--accent); width:0%; transition:width .2s; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:24px; max-width:640px; margin:0 auto; }
  .kind-tag { display:inline-block; font-size:11px; text-transform:uppercase; letter-spacing:.04em; border-radius:20px; padding:2px 10px; margin-bottom:12px; }
  .kind-ai_flag { color:var(--accent); border:1px solid var(--accent); }
  .kind-ambiguous { color:var(--warn); border:1px solid var(--warn); }
  .record-box { background:#111726; border:1px solid var(--border); border-radius:8px; padding:14px; margin-bottom:14px; font-size:13px; line-height:1.7; }
  .record-box b { color:var(--muted); font-weight:500; }
  .reasoning-box { background:rgba(91,141,239,.08); border-left:3px solid var(--accent); padding:10px 14px; margin-bottom:20px; font-size:13px; }
  .actions { display:flex; gap:10px; }
  button.act { flex:1; padding:12px; border-radius:8px; border:none; font-size:14px; font-weight:600; cursor:pointer; }
  .btn-confirm { background:var(--good); color:#052; }
  .btn-reject { background:var(--bad); color:#300; }
  .btn-unsure { background:#333c52; color:var(--text); }
  .btn-nav { background:transparent; border:1px solid var(--border); color:var(--muted); flex:0 0 auto; padding:12px 18px; }
  .footer-actions { max-width:640px; margin:20px auto 0; display:flex; justify-content:space-between; align-items:center; }
  .export-btn { background:var(--accent); color:#fff; border:none; border-radius:8px; padding:10px 18px; font-size:13px; cursor:pointer; }
  .done-banner { max-width:640px; margin:0 auto; background:var(--card); border:1px solid var(--good); border-radius:12px; padding:24px; text-align:center; color:var(--good); }
</style>
</head>
<body>
  <h1>Data Quality Audit — Review Queue</h1>
  <div class="subtitle">AI-flagged records and ambiguous near-duplicates, for a human to confirm.</div>

  <div id="modeBanner" class="mode-banner"></div>

  <div class="filters">
    <button class="filter-btn active" data-f="all" onclick="setFilter('all')">All (<span id="cntAll"></span>)</button>
    <button class="filter-btn" data-f="ai_flag" onclick="setFilter('ai_flag')">AI Flags (<span id="cntFlag"></span>)</button>
    <button class="filter-btn" data-f="ambiguous" onclick="setFilter('ambiguous')">Ambiguous (<span id="cntAmbig"></span>)</button>
  </div>

  <div class="progress-wrap">
    <span id="progressLabel">0 / 0 reviewed</span>
    <div class="progress-bar"><div class="progress-fill" id="progressFill"></div></div>
    <span id="progressPct">0%</span>
  </div>

  <div id="cardArea"></div>

  <div class="footer-actions">
    <div id="navButtons"></div>
    <button class="export-btn" onclick="exportCSV()">Export decisions as CSV</button>
  </div>

<script>
const ALL_RECORDS = __DATA_JSON__;
const MODE = "__MODE__";
let filter = 'all';
let idx = 0;
const decisions = {};

const modeText = {
  dry_run: "⚠ Showing DRY-RUN fixture output, not a real model call. Run ai_audit.py with a real API key for genuine results.",
  real_api: "✓ Showing real Claude API output (automated pipeline).",
  claude_direct: "✓ Showing real Claude judgment from a direct build-session review (no API key available yet) — genuine reasoning, not a fixture.",
  unknown: "No audit run found yet — run ai_audit.py first."
};
document.getElementById('modeBanner').className = 'mode-banner mode-' + MODE;
document.getElementById('modeBanner').innerText = modeText[MODE] || modeText.unknown;

function currentList() {
  return filter === 'all' ? ALL_RECORDS : ALL_RECORDS.filter(r => r.kind === filter);
}

function setFilter(f) {
  filter = f; idx = 0;
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.toggle('active', b.dataset.f === f));
  render();
}

document.getElementById('cntAll').innerText = ALL_RECORDS.length;
document.getElementById('cntFlag').innerText = ALL_RECORDS.filter(r=>r.kind==='ai_flag').length;
document.getElementById('cntAmbig').innerText = ALL_RECORDS.filter(r=>r.kind==='ambiguous').length;

function render() {
  const list = currentList();
  const reviewed = list.filter(r => decisions[r.id]).length;
  document.getElementById('progressLabel').innerText = `${reviewed} / ${list.length} reviewed`;
  document.getElementById('progressPct').innerText = list.length ? `${Math.round(100*reviewed/list.length)}%` : '0%';
  document.getElementById('progressFill').style.width = list.length ? `${100*reviewed/list.length}%` : '0%';

  if (list.length === 0) {
    document.getElementById('cardArea').innerHTML = `<div class="done-banner">No records in this view.</div>`;
    document.getElementById('navButtons').innerHTML = '';
    return;
  }
  if (idx >= list.length) {
    document.getElementById('cardArea').innerHTML = `<div class="done-banner">
      <div style="font-size:32px;">✓</div>
      <div style="font-size:16px; margin-top:8px;">All ${list.length} reviewed in this view.</div>
    </div>`;
    document.getElementById('navButtons').innerHTML = idx > 0 ? `<button class="btn-nav" onclick="goto(${idx-1})">&larr; Back</button>` : '';
    return;
  }

  const r = list[idx];
  document.getElementById('cardArea').innerHTML = `
    <div class="card">
      <span class="kind-tag kind-${r.kind}">${r.kind === 'ai_flag' ? 'AI Flag' : 'Ambiguous Pair'}: ${r.issue_type.replace(/_/g,' ')}</span>
      <div class="record-box">
        <b>Record:</b> ${r.unique_key}<br>
        <b>Complaint type:</b> ${r.complaint_type}<br>
        ${r.descriptor ? `<b>Descriptor:</b> ${r.descriptor}<br>` : ''}
        <b>Address:</b> ${r.address} ${r.city ? '· ' + r.city : ''}<br>
        ${r.borough ? `<b>Borough:</b> ${r.borough} &nbsp; <b>Zip:</b> ${r.zip}<br>` : ''}
        <b>Status:</b> ${r.status}<br>
        ${r.resolution ? `<b>Resolution:</b> ${r.resolution}` : ''}
      </div>
      <div class="reasoning-box">${r.confidence !== null && r.confidence !== undefined ? `<b>Confidence: ${r.confidence}%</b><br>` : ''}${r.reasoning}</div>
      <div class="actions">
        <button class="act btn-confirm" onclick="decide('confirm')">Confirm real issue</button>
        <button class="act btn-reject" onclick="decide('reject')">Reject / not an issue</button>
        <button class="act btn-unsure" onclick="decide('unsure')">Unsure</button>
      </div>
    </div>
  `;
  document.getElementById('navButtons').innerHTML = idx > 0 ? `<button class="btn-nav" onclick="goto(${idx-1})">&larr; Back</button>` : '';
}

function decide(d) {
  const list = currentList();
  decisions[list[idx].id] = d;
  idx++;
  render();
}
function goto(i) { idx = i; render(); }

function exportCSV() {
  const rows = [["id","kind","unique_key","issue_type","confidence","reviewer_decision"]];
  ALL_RECORDS.forEach(r => rows.push([r.id, r.kind, r.unique_key, r.issue_type, r.confidence ?? '', decisions[r.id] || 'not_reviewed']));
  const csv = rows.map(row => row.map(v => `"${String(v).replace(/"/g,'""')}"`).join(',')).join('\\n');
  const blob = new Blob([csv], {type:'text/csv'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'audit_review_decisions.csv';
  a.click();
}

render();
</script>
</body>
</html>
"""

html_out = HTML.replace("__DATA_JSON__", DATA_JSON).replace("__MODE__", mode)
(OUT_DIR / "index.html").write_text(html_out)
print(f"Wrote {OUT_DIR / 'index.html'}  ({len(flag_records)} AI flags, {len(ambig_records)} ambiguous pairs)")
