# Methodology

## Data source

600 real, live records pulled from the NYC 311 Service Requests Open Data API (`data.cityofnewyork.us/resource/erm2-nwe9.json`) — not synthetic data. This is real, messy, unfiltered public data with genuine data quality issues already in it, which is a stronger portfolio story than manufactured mess: the problems found here are real problems a real city's data actually has.

## Building ground truth (the part that has to be trustworthy before anything else matters)

Before evaluating any AI output, I hand-verified a ground truth set by starting from heuristics and checking each one against the actual data rather than trusting it blindly:

**missing_location** (20 records) — `borough` is "Unspecified" and both `city` and `incident_zip` are blank. Unambiguous: there's no usable location data on these records at all.

**systematic_missing_descriptor** (9 records) — the `descriptor` field is missing in 100% of that complaint type's occurrences in this sample (verified per-type, not assumed). "Illegal Fireworks," "Bike/Roller/Skate," and "Encampment" all show this pattern — it looks like the 311 intake form doesn't offer a descriptor option for these complaint types, which is a system/form-design issue worth documenting, not a per-record data entry error.

**system_confirmed_duplicate** (1 record) — NYC's own resolution text explicitly states "this complaint is a duplicate of a previously filed complaint." The source system handed us this ground truth directly.

## A heuristic I built, tested, and rejected

The obvious next heuristic was "same address + same complaint_type + reported within a short time window = duplicate." I tested it with a 30-minute window and got **86 candidates** — far more than seemed plausible for a random 600-record sample.

Looking at the actual records, almost all of them were the same pattern: multiple different neighbors independently calling 311 about the same ongoing noise complaint (a loud party, a barking dog) within a few minutes of each other. NYC 311 intentionally logs these as separate reports — each caller gets their own case — rather than merging them, because from the city's perspective each one is a legitimate, distinct report of a real ongoing condition, not a duplicate data entry error.

Treating these as ground-truth duplicates would have taught the wrong lesson to anything scored against it. They're kept in `data/ambiguous_candidates.csv` and surfaced in the review tool as genuinely ambiguous material for human judgment, but explicitly excluded from the ground truth used to score AI performance.

**Why this matters for the project overall:** this is exactly the kind of trap an AI auditor (or a junior analyst) can fall into — a heuristic that looks obviously correct in isolation but is wrong once you understand the domain. Catching it before it corrupted the ground truth is the actual skill being demonstrated here, more than the matching logic itself.

## The AI audit step

`src/ai_audit.py` batches records (default 20 per call) and sends them to Claude with a system prompt that explicitly tells the model what NOT to flag — e.g., a blank `resolution_description` is normal and expected for an open/in-progress case, not a data quality issue. Without that instruction, a naive prompt would flag ~68% of this dataset (407/600 records have a blank resolution) as "missing data," which would be useless — most of those are simply not resolved yet.

Uses Claude Haiku by default: cheap and fast, appropriate for this kind of bulk classification-style flagging task where the categories are relatively well-defined, rather than a task requiring deep reasoning.

## Two ways to run it

`--dry-run` uses a rule-based fixture instead of a real model call — free, and it verifies the entire harness (batching, prompt construction, JSON parsing, CSV/dashboard output) works correctly before spending any money on the real thing. **Dry-run results are a plumbing test, not a performance claim** — the fixture was built from the same rules as ground truth, so it scoring 100% is expected, not impressive. Every output file (dashboard, review tool, scoring summary) is tagged with which mode produced it specifically so this distinction is never lost downstream.

The real run (no flag, `ANTHROPIC_API_KEY` set) calls the actual API and produces genuine, unknown-in-advance results — see `docs/results.md` for how to run it and where the real numbers go once you have them.
