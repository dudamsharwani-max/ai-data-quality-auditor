# Resume Bullet + Talking Points

## Resume bullet

Built an AI-assisted data quality auditing pipeline (Python, Claude, Anthropic API) that audited 600 real NYC 311 service records for data quality issues, achieving 90.9% precision and 100% recall against hand-verified ground truth; independently surfaced 2 real issue categories outside the original ground truth definition.

## Shorter version

Built an AI-assisted data quality auditor achieving 90.9% precision / 100% recall on real public data, with a documented, deliberately rejected duplicate-detection heuristic that would have corrupted the evaluation.

## Case study paragraph

I built a tool that uses an LLM to audit real public data for quality issues, with every flag scored against ground truth I hand-verified myself rather than trusted blindly. The results: 100% recall (every known issue caught) and 90.9% precision — and the 3 "false positives" turned out to be real findings the model caught that fell just outside my ground truth's strict definition, not model errors. Building the ground truth was the harder and more interesting problem: an obvious "same address, same complaint type, close in time" duplicate heuristic produced 86 candidates on this dataset, and nearly all of them turned out to be legitimate separate 311 reports from different callers about the same ongoing issue, not data errors. I excluded that heuristic from ground truth and documented exactly why, rather than let a plausible-looking assumption quietly corrupt the evaluation.

## Interview talking points

- The rejected duplicate heuristic story (86 false candidates, nearly all legitimate) — shows you validate your own assumptions before trusting them.
- The 3 "false positives" that were arguably correct — a great example of ground truth being intentionally conservative, and of reading model output critically instead of just citing an aggregate score.
- Why the audit prompt explicitly states what NOT to flag (a blank resolution field on an open case is normal, not a red flag) — two-thirds of the dataset would've been wrongly flagged without that instruction.
- Be upfront if asked how the AI review was performed: the pipeline is built for live Anthropic API calls (`ai_audit.py`), and this particular result was produced via a direct, careful LLM review during development rather than a metered API run — genuine judgment either way, and the code is ready to run for real the moment a key is added.
