# AI-Assisted Data Quality Auditor (with Human-in-the-Loop Validation)

Uses Claude to flag data quality issues in real NYC 311 service request data, with every flag scored against hand-verified ground truth and anything the model isn't confident about routed to a human review tool — rather than trusting AI output blindly.

## Why this exists

AI tools like Claude and ChatGPT are increasingly used to speed up data quality review, but raw AI output can't be trusted without validation. This project builds that validation layer explicitly: real data, hand-verified ground truth, a documented prompt designed to avoid an obvious false-positive trap, and honest scoring — including a full writeup of a heuristic I built, tested, and rejected because it would have poisoned the ground truth.

## Setup

**1. Install dependencies:**
```bash
pip3 install --break-system-packages pandas anthropic
```

**2. Set your Anthropic API key** (get one at console.anthropic.com if you don't have one):
```bash
export ANTHROPIC_API_KEY="your-key-here"
```
Do this in the same terminal session you'll run the scripts from, or add it to your `~/.zshrc` / `~/.bash_profile` to persist it across sessions. **Never commit your key to git or share it with anyone** — the `.gitignore` in this repo already excludes any `.env` file if you choose to use one instead.

## Quick start

```bash
# Ground truth is already built and included (data/ground_truth_issues.csv),
# but you can rebuild it from the raw data anytime:
python3 src/build_ground_truth.py

# Test the harness for free first (no API calls, no cost):
python3 src/ai_audit.py --dry-run
python3 src/score_audit.py

# Then run for real, small and cheap first:
python3 src/ai_audit.py --limit 40
python3 src/score_audit.py

# Then the full run:
python3 src/ai_audit.py
python3 src/score_audit.py
python3 src/build_dashboard.py
python3 src/build_review_ui.py
```

Open `dashboard/index.html` and `review_tool/index.html` in a browser afterward.

## Project structure

```
src/
  build_ground_truth.py   hand-verified ground truth from real data + a rejected heuristic writeup
  ai_audit.py               the LLM-calling audit step (real API or --dry-run fixture)
  score_audit.py            precision/recall against ground truth
  build_dashboard.py       self-contained HTML dashboard
  build_review_ui.py       human review queue (AI flags + ambiguous near-duplicates)
data/
  nyc311_sample.csv         600 real records pulled live from NYC Open Data
  ground_truth_issues.csv   30 hand-verified issues across 3 categories
  ambiguous_candidates.csv  86 near-duplicate candidates deliberately excluded from ground truth
  ai_flags.csv              output of the last ai_audit.py run
  audit_run_metadata.json   tags every run as dry_run or real_api so nothing downstream is misleading
docs/
  methodology.md            data source, ground truth construction, the rejected-heuristic story
  results.md                dry-run harness verification + template for your real results
```

## A note on cost

Claude Haiku, ~20 records per API call, 600 records total ≈ 30 calls. This should cost well under a dollar for the full dataset — check current Anthropic pricing before running at larger scale, and use `--limit` to test cheaply first.
