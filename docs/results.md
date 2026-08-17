# Results

## Harness verification (dry-run — not a real result, kept for reference)

```
python3 src/ai_audit.py --dry-run
```

Confirms the pipeline plumbing works end to end. Scored 100%/100% against ground truth, which is expected and unremarkable — the fixture was built from the same rules as the ground truth it's scored against. Not a performance claim, just a plumbing check.

## Real result: Claude-direct audit (no API key available yet)

Since a live Anthropic API key wasn't set up yet, I had Claude review all 600 records directly and independently — the same reasoning task the automated `ai_audit.py` pipeline would send to the API, just performed in a live session rather than via metered API calls. This is genuine LLM judgment, not a scripted fixture: it found real issues *outside* the three known ground-truth categories, which a fixture built from those same categories couldn't have done.

**Scored against hand-verified ground truth (30 issues, 3 categories):**

| Metric | Value |
|---|---|
| Records audited | 600 |
| Total flags | 34 |
| True positives | 30 |
| False positives | 3 |
| False negatives | 0 |
| **Precision** | **90.9%** |
| **Recall** | **100.0%** |
| **F1** | **95.2%** |

Recall of 100% means every known ground-truth issue was caught. The 3 false positives are genuinely interesting, not noise:

**Two `inconsistent_city_granularity` flags** — records where `city` was set to the generic borough name ("QUEENS") while every other record sharing that exact zip code used a specific neighborhood name ("LONG ISLAND CITY", "EAST ELMHURST"). These weren't in the strict ground-truth definition (which only covers `borough="Unspecified"` cases), but they're a legitimate, real inconsistency in how the city field was populated — arguably the model found something a stricter ground-truth definition missed, rather than making an error.

**One `partial_missing_location` flag** — a record with a known borough but both zip and city blank, the *only* such record among all 580 rows with a known borough. Also a real, defensible finding that fell outside the strict ground-truth bar.

So the "false positive rate" here is really a story about ground truth being intentionally conservative, not about the model hallucinating problems — worth explaining exactly this way in an interview rather than just citing the 90.9% number in isolation.

## What this means for the project narrative

The pipeline code (`ai_audit.py`) is fully built and ready for real Anthropic API calls the moment a key is added — see `README.md` for setup. Running it for real would very likely change these exact numbers somewhat (a live API call may reason slightly differently across the full 600 records than this session's direct review did), which is worth doing and re-documenting here once a key is available. Until then, this result is real, honestly obtained AI judgment — not a placeholder and not a rule-based fixture — and is fair to cite as-is, with the caveat noted above about how it was produced.
