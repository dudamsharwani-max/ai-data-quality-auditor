"""
ai_audit.py

The core "AI-assisted" step: sends batches of real NYC 311 records to
an LLM (Claude) and asks it to flag data quality issues, with
reasoning and a confidence score per flag. This is the part that
costs money and needs a real API key -- everything else in this
project (ground truth, scoring, dashboard, review UI) runs for free.

Two modes:
  --dry-run   Uses a canned fixture response instead of calling the
              API. Verifies the whole harness (batching, prompt
              construction, JSON parsing, CSV output) works correctly
              without needing a key or spending money. Use this first.
  (default)   Calls the real Anthropic API. Requires ANTHROPIC_API_KEY
              set in your environment (see README for setup).

Cost control: uses Claude Haiku by default (cheap, fast, good enough
for bulk classification-style flagging), batches multiple records per
call instead of one-call-per-record, and supports --limit to test on
a small slice before running the full dataset.

Usage:
    python3 src/ai_audit.py --dry-run                  # free, verifies logic
    python3 src/ai_audit.py --limit 40                 # real API, small + cheap test
    python3 src/ai_audit.py                             # real API, full 600-record run
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

SYSTEM_PROMPT = """You are a data quality auditor reviewing NYC 311 service request records.

For each record, decide if it has a genuine data quality issue. Only flag real issues -- do not flag things that are normal/expected:
- A blank resolution_description is NORMAL and expected when status is "In Progress" or "Open" -- do NOT flag this.
- A blank descriptor is worth flagging ONLY if it seems like an isolated data entry gap, not if the complaint_type itself never has a descriptor (you won't always be able to tell this from one batch -- flag with lower confidence if unsure).
- Focus on: missing location data (borough/city/zip all blank or "Unspecified" with no other location info), values that look like data entry errors, and any explicit mention of "duplicate" in resolution text.

Return ONLY a JSON array (no markdown fences, no prose before or after), one object per record that has an issue (skip records with no issue entirely):
[{"unique_key": "...", "issue_type": "...", "confidence": 0-100, "reasoning": "one sentence"}]
"""


def build_batches(df, batch_size):
    records = df.to_dict(orient="records")
    for i in range(0, len(records), batch_size):
        yield records[i:i + batch_size]


def clean_json_response(text):
    """Strip markdown code fences if the model wraps its JSON in them anyway."""
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


def call_claude(batch, model):
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from environment
    payload = json.dumps(batch, default=str)
    response = client.messages.create(
        model=model,
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Records to audit:\n{payload}"}],
    )
    text = response.content[0].text
    usage = {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
    return text, usage


def dry_run_fixture(batch):
    """
    Canned response standing in for a real API call -- returns flags only
    for records that actually match the known issue patterns in the
    sample data, so the fixture is realistic rather than arbitrary.
    """
    flags = []
    for r in batch:
        if r.get("borough") == "Unspecified" and pd.isna(r.get("city")) and pd.isna(r.get("incident_zip")):
            flags.append({"unique_key": str(r["unique_key"]), "issue_type": "missing_location",
                           "confidence": 88, "reasoning": "borough unspecified with no city or zip on file"})
        elif isinstance(r.get("resolution_description"), str) and "duplicate" in r["resolution_description"].lower():
            flags.append({"unique_key": str(r["unique_key"]), "issue_type": "possible_duplicate",
                           "confidence": 95, "reasoning": "resolution text references a duplicate complaint"})
        elif pd.isna(r.get("descriptor")):
            flags.append({"unique_key": str(r["unique_key"]), "issue_type": "missing_descriptor",
                           "confidence": 55, "reasoning": "descriptor field blank, unclear if systematic"})
    return json.dumps(flags), {"input_tokens": 0, "output_tokens": 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="use a fixture instead of calling the real API")
    parser.add_argument("--limit", type=int, default=None, help="only audit the first N records (cost control)")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--model", type=str, default="claude-haiku-4-5-20251001",
                         help="cheap/fast model, good enough for bulk flagging")
    args = parser.parse_args()

    df = pd.read_csv(DATA / "nyc311_sample.csv")
    if args.limit:
        df = df.head(args.limit)

    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set. Run with --dry-run to test without a key, "
              "or set your key first -- see README for setup.", file=sys.stderr)
        sys.exit(1)

    all_flags = []
    total_usage = {"input_tokens": 0, "output_tokens": 0}
    batches = list(build_batches(df, args.batch_size))
    print(f"Auditing {len(df)} records in {len(batches)} batches of up to {args.batch_size}"
          f"{' (DRY RUN -- no API calls, no cost)' if args.dry_run else f' using {args.model}'}...")

    for i, batch in enumerate(batches):
        if args.dry_run:
            text, usage = dry_run_fixture(batch)
        else:
            text, usage = call_claude(batch, args.model)
        total_usage["input_tokens"] += usage["input_tokens"]
        total_usage["output_tokens"] += usage["output_tokens"]

        try:
            flags = json.loads(clean_json_response(text))
        except json.JSONDecodeError:
            print(f"  batch {i+1}: could not parse response as JSON, skipping. Raw: {text[:200]}")
            continue

        all_flags.extend(flags)
        print(f"  batch {i+1}/{len(batches)}: {len(flags)} issues flagged")

    flags_df = pd.DataFrame(all_flags)
    flags_df.to_csv(DATA / "ai_flags.csv", index=False)

    print(f"\nTotal flags: {len(flags_df)}")
    est_cost = None
    if not args.dry_run:
        # Haiku pricing as of this writing -- check current rates before trusting this number,
        # pricing changes over time and this is illustrative, not authoritative.
        est_cost = total_usage["input_tokens"] / 1_000_000 * 1.00 + total_usage["output_tokens"] / 1_000_000 * 5.00
        print(f"Token usage: {total_usage['input_tokens']} in / {total_usage['output_tokens']} out")
        print(f"Estimated cost: ${est_cost:.4f} (approximate -- verify against current Anthropic pricing)")

    import datetime
    metadata = {
        "mode": "dry_run" if args.dry_run else "real_api",
        "model": "fixture (not a real model)" if args.dry_run else args.model,
        "records_audited": len(df),
        "batch_size": args.batch_size,
        "flags_written": len(flags_df),
        "estimated_cost_usd": round(est_cost, 4) if est_cost is not None else None,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    with open(DATA / "audit_run_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)
    if args.dry_run:
        print("\n*** DRY RUN: these flags came from a rule-based fixture standing in for the LLM, "
              "not a real model call. Any scoring against this is a harness sanity check, NOT a real "
              "performance result. Run without --dry-run (with ANTHROPIC_API_KEY set) for real numbers. ***")
    print(f"Wrote {DATA / 'ai_flags.csv'} and {DATA / 'audit_run_metadata.json'}")


if __name__ == "__main__":
    main()
