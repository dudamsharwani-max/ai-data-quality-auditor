"""
build_ground_truth.py

Week 1 equivalent for this project: hand-verified ground truth built
by an analyst (me), not guessed at. This is what the AI auditor's
flags get scored against later.

Methodology: start from heuristics, then verify each category against
the actual data before trusting it as ground truth. Three categories
made the cut because they're defensible, not just "looks weird":

1. missing_location -- borough is "Unspecified" AND both city and zip
   are blank. A real, unambiguous location-data gap.
2. systematic_missing_descriptor -- a complaint_type where the
   descriptor field is missing 100% of the time in this sample (not
   just some rows). That's a form-design pattern, not random data
   entry error -- worth flagging as a system quirk to document, not
   "bad data" to fix record-by-record.
3. system_confirmed_duplicate -- NYC's own resolution text explicitly
   says "this complaint is a duplicate of a previously filed
   complaint." This is ground truth the source system already gave us
   for free.

One category was explicitly REJECTED after checking: "same address +
same complaint_type within 30 minutes" looked like an obvious duplicate
heuristic, but produced 86 candidates -- almost all of them multiple
different neighbors calling about the same ongoing noise complaint,
which 311 intentionally tracks as separate reports, not duplicates.
Treating time/location proximity as a duplicate signal here would have
produced a ground truth set that's mostly wrong. Those 86 are kept
separately as "ambiguous" review-queue material, not counted as true
positives -- this is exactly the kind of naive-heuristic trap the AI
auditor also needs to avoid.

Run:
    python3 src/build_ground_truth.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

df = pd.read_csv(DATA / "nyc311_sample.csv", parse_dates=["created_date"])

issues = []

# --- Category 1: missing_location ---
missing_loc = df[(df["borough"] == "Unspecified") & df["city"].isna() & df["incident_zip"].isna()]
for _, r in missing_loc.iterrows():
    issues.append({
        "unique_key": r["unique_key"], "issue_type": "missing_location", "severity": "medium",
        "reasoning": "borough=Unspecified with both city and zip blank -- no usable location data for this record",
    })

# --- Category 2: systematic_missing_descriptor ---
# verify: which complaint types are missing descriptor in EVERY row, not just some
missing_desc = df[df["descriptor"].isna()]
systematic_types = []
for ct in missing_desc["complaint_type"].unique():
    total = len(df[df["complaint_type"] == ct])
    missing = len(df[(df["complaint_type"] == ct) & (df["descriptor"].isna())])
    if missing == total:  # 100% missing -- systematic, not random
        systematic_types.append(ct)

for _, r in df[df["complaint_type"].isin(systematic_types) & df["descriptor"].isna()].iterrows():
    issues.append({
        "unique_key": r["unique_key"], "issue_type": "systematic_missing_descriptor", "severity": "low",
        "reasoning": f"complaint_type '{r['complaint_type']}' is missing descriptor in 100% of its "
                     f"occurrences in this sample -- looks like a form-design gap, not a data entry error",
    })

# --- Category 3: system_confirmed_duplicate ---
confirmed_dupes = df[df["resolution_description"].str.contains("duplicate", case=False, na=False)]
for _, r in confirmed_dupes.iterrows():
    issues.append({
        "unique_key": r["unique_key"], "issue_type": "system_confirmed_duplicate", "severity": "high",
        "reasoning": "agency's own resolution text explicitly states this is a duplicate of a prior complaint",
    })

ground_truth = pd.DataFrame(issues)
ground_truth.to_csv(DATA / "ground_truth_issues.csv", index=False)

# --- Ambiguous candidates: rejected as ground truth, kept for the review queue ---
df_sorted = df.sort_values(["incident_address", "complaint_type", "created_date"])
ambiguous = []
for (addr, ct), g in df_sorted.groupby(["incident_address", "complaint_type"]):
    if len(g) < 2 or pd.isna(addr):
        continue
    g = g.sort_values("created_date")
    times, keys = g["created_date"].tolist(), g["unique_key"].tolist()
    for i in range(1, len(times)):
        diff = (times[i] - times[i - 1]).total_seconds()
        if diff <= 1800:
            ambiguous.append({
                "unique_key_a": keys[i - 1], "unique_key_b": keys[i], "incident_address": addr,
                "complaint_type": ct, "seconds_apart": diff,
                "note": "same address+type within 30 min -- likely separate real reports of an ongoing "
                        "issue (e.g. noise complaint), NOT a confirmed duplicate. Flagged for human judgment only.",
            })

pd.DataFrame(ambiguous).to_csv(DATA / "ambiguous_candidates.csv", index=False)

print(f"Ground truth issues: {len(ground_truth)} across {ground_truth['issue_type'].nunique()} categories")
print(ground_truth["issue_type"].value_counts())
print(f"\nClean records (no flagged issue): {len(df) - len(ground_truth)}")
print(f"Ambiguous near-duplicate candidates (NOT counted as ground truth): {len(ambiguous)}")
print(f"\nWrote {DATA / 'ground_truth_issues.csv'} and {DATA / 'ambiguous_candidates.csv'}")
