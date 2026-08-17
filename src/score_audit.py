"""
score_audit.py

Scores whatever is in data/ai_flags.csv (from a dry-run OR a real API
run -- this script doesn't care which) against the hand-verified
ground truth built by build_ground_truth.py.

Two things get measured, and they matter for different reasons:
  1. Record-level precision/recall: did the AI correctly identify
     WHICH records have a real issue, regardless of whether its label
     for the issue matches ours exactly.
  2. False positive rate: of the records the AI flagged that are
     actually clean, how many -- this is the number that determines
     whether a human reviewer would trust this tool or start ignoring
     it after wading through junk flags.

Run after ai_audit.py (dry-run or real):
    python3 src/score_audit.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

ai_flags = pd.read_csv(DATA / "ai_flags.csv")
ground_truth = pd.read_csv(DATA / "ground_truth_issues.csv")
full_data = pd.read_csv(DATA / "nyc311_sample.csv")

all_keys = set(full_data["unique_key"])
gt_flagged_keys = set(ground_truth["unique_key"])
ai_flagged_keys = set(ai_flags["unique_key"].astype(int)) if len(ai_flags) else set()

true_positives = ai_flagged_keys & gt_flagged_keys
false_positives = ai_flagged_keys - gt_flagged_keys
false_negatives = gt_flagged_keys - ai_flagged_keys
true_negatives = all_keys - ai_flagged_keys - gt_flagged_keys

precision = len(true_positives) / len(ai_flagged_keys) if ai_flagged_keys else float("nan")
recall = len(true_positives) / len(gt_flagged_keys) if gt_flagged_keys else float("nan")
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else float("nan")

print("=== Record-level scoring ===")
print(f"Total records: {len(all_keys)}")
print(f"Ground truth issues: {len(gt_flagged_keys)}")
print(f"AI flagged: {len(ai_flagged_keys)}")
print(f"True positives:  {len(true_positives)}")
print(f"False positives: {len(false_positives)}  <- clean records the AI incorrectly flagged")
print(f"False negatives: {len(false_negatives)}  <- real issues the AI missed")
print(f"True negatives:  {len(true_negatives)}")
print(f"\nPrecision: {precision:.1%}   (of what the AI flagged, how much was real)")
print(f"Recall:    {recall:.1%}   (of real issues, how much the AI caught)")
print(f"F1:        {f1:.1%}")

if false_positives:
    print(f"\n=== False positives (worth a human glance) ===")
    fp_detail = ai_flags[ai_flags["unique_key"].astype(int).isin(false_positives)]
    print(fp_detail[["unique_key", "issue_type", "confidence", "reasoning"]].to_string(index=False))

if false_negatives:
    print(f"\n=== False negatives (real issues the AI missed) ===")
    fn_detail = ground_truth[ground_truth["unique_key"].isin(false_negatives)]
    print(fn_detail[["unique_key", "issue_type", "severity", "reasoning"]].to_string(index=False))

# Category alignment: for correctly-flagged records, does the AI's label match ours?
if true_positives:
    ai_tp = ai_flags.copy()
    ai_tp["unique_key"] = ai_tp["unique_key"].astype(int)
    ai_tp = ai_tp[ai_tp["unique_key"].isin(true_positives)]
    merged = ai_tp.merge(ground_truth, on="unique_key", suffixes=("_ai", "_truth"))
    print(f"\n=== Label alignment on correctly-flagged records ===")
    if not merged.empty and "issue_type_ai" in merged.columns:
        print(merged[["unique_key", "issue_type_ai", "issue_type_truth", "confidence"]].to_string(index=False))

summary = pd.DataFrame([{
    "total_records": len(all_keys), "ground_truth_issues": len(gt_flagged_keys),
    "ai_flagged": len(ai_flagged_keys), "true_positives": len(true_positives),
    "false_positives": len(false_positives), "false_negatives": len(false_negatives),
    "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
}])
summary.to_csv(DATA / "audit_scoring_summary.csv", index=False)
print(f"\nWrote {DATA / 'audit_scoring_summary.csv'}")
