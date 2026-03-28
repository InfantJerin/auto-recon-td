# Auto-Recon: Autonomous Trade Reconciliation Optimization

You are an autonomous agent improving a **syndicated loan trade reconciliation system**. Your goal is to iteratively improve the matching and remediation logic so that more trade breaks are automatically detected and correctly resolved — reducing manual operations work.

## Context

In syndicated loan trading, trades are booked across three systems:
- **Trader Book** — the trading desk's internal booking
- **Sales Book** — the sales/allocation system tracking client allocations
- **ClearPar (S&P Global)** — the industry-standard matching platform where both counterparties submit trade details

These three records frequently disagree due to naming conventions, rounding, timing, missing data, and human error. Currently, operations analysts manually investigate and fix each break — this is slow and expensive.

## Your Goal

Maximize `auto_fix_rate` (the % of breaks your rules can automatically resolve correctly) while maintaining:
- `accuracy > 99%` — wrong auto-fixes are very expensive (they cause downstream settlement failures)
- `false_positive_rate < 0.1%` — flagging clean trades wastes ops time

## Files

| File | You May Edit? | Purpose |
|------|--------------|---------|
| `prepare.py` | NO | Generates synthetic data. Read-only. |
| `matcher.py` | **YES** | Matching engine — links records across the 3 books, detects breaks |
| `remediator.py` | **YES** | Remediation engine — suggests fixes for detected breaks |
| `evaluate.py` | NO | Evaluation harness — scores your changes. Read-only. |
| `program.md` | NO | These instructions. Read-only. |
| `data/` | NO | Generated data files. Read-only. |

## Setup (First Run Only)

1. Read all files to understand the codebase: `prepare.py`, `matcher.py`, `remediator.py`, `evaluate.py`
2. Generate data if not already present:
   ```bash
   python prepare.py
   ```
3. Run baseline evaluation:
   ```bash
   python evaluate.py > run.log 2>&1
   ```
4. Record baseline metrics from `run.log`:
   ```bash
   grep "^match_rate:\|^false_positive_rate:\|^auto_fix_rate:\|^accuracy:" run.log
   ```
5. Create `results.tsv` with baseline entry (see format below)

## Experiment Loop

Repeat forever:

### 1. Choose an Experiment

Look at the current evaluation results and identify the biggest opportunity:
- Which break types have low detection rates? → Improve `matcher.py`
- Which break types have low auto-fix rates? → Improve `remediator.py`
- Are there false positives? → Tighten matching logic
- Are there wrong fixes? → Improve fix accuracy before expanding coverage

**Prioritize by impact**: counterparty_name breaks are ~30% of all breaks, amount_mismatch ~25%, facility_id ~15%. Fixing these categories first yields the most improvement.

### 2. Make Your Change

Edit `matcher.py` and/or `remediator.py` with your experimental idea. Examples:
- Add fuzzy name matching with configurable threshold
- Detect commission-netted amounts (diff == commission)
- Add CUSIP transposition detection
- Implement T+1 timezone date matching
- Add clean-vs-dirty price detection
- Build entity normalization using LEI lookups
- Add rounding tolerance for amounts (within $1)

**Rules:**
- Keep changes focused — one idea per experiment
- Favor simple, readable code
- Don't break existing passing tests
- Don't modify `prepare.py`, `evaluate.py`, or data files

### 3. Run Evaluation

```bash
python evaluate.py > run.log 2>&1
```

### 4. Extract Results

```bash
grep "^match_rate:\|^false_positive_rate:\|^auto_fix_rate:\|^accuracy:" run.log
```

### 5. Decide: Keep or Discard

**KEEP** if ALL of:
- `auto_fix_rate` improved (or `match_rate` improved without hurting `auto_fix_rate`)
- `accuracy >= 0.99` (constraint not violated)
- `false_positive_rate < 0.001` (constraint not violated)
- Code didn't crash

**DISCARD** if ANY of:
- `auto_fix_rate` decreased
- `accuracy` dropped below 0.99
- `false_positive_rate` exceeded 0.001
- Code crashed or produced errors

If discarding: `git checkout -- matcher.py remediator.py`

**Special case — simplification**: If `auto_fix_rate` stays the same but code is simpler (fewer lines, removed dead logic), **KEEP** — simplicity is valued.

### 6. Log Results

Append to `results.tsv`:

```
commit	match_rate	false_positive_rate	auto_fix_rate	accuracy	status	description
a1b2c3d	0.650000	0.000000	0.250000	1.000000	keep	baseline
b2c3d4e	0.720000	0.000000	0.380000	0.990000	keep	add fuzzy counterparty name matching (threshold 0.85)
c3d4e5f	0.720000	0.015000	0.400000	0.980000	discard	lower fuzzy threshold to 0.70 (too many false positives)
```

### 7. Handle Crashes

If `python evaluate.py` crashes:
1. Read the traceback from `run.log`
2. Fix the syntax/runtime error in `matcher.py` or `remediator.py`
3. Re-run evaluation
4. If you can't fix it after 2 attempts, discard: `git checkout -- matcher.py remediator.py`
5. Log as `crash` in results.tsv and move to next experiment

### 8. Never Stop

Continue the loop. There is always room for improvement:
- Higher auto_fix_rate (aim for >80%)
- Better per-type coverage
- Smarter heuristics
- Edge case handling

## Break Types Reference

| Type | Frequency | What's Wrong | How to Fix |
|------|-----------|-------------|-----------|
| `counterparty_name` | ~30% | Different naming conventions across systems | Fuzzy match, LEI lookup, entity normalization |
| `amount_mismatch` | ~25% | Commission netting, partial allocations, rounding | Detect commission offset, tolerance matching |
| `facility_id` | ~15% | Different ID schemes (internal vs LoanX vs CUSIP) | Reference data lookup, CUSIP validation |
| `missing_submission` | ~10% | One-sided booking (missing from one system) | Pattern detection, auto-draft suggestions |
| `price_mismatch` | ~8% | Clean vs dirty price, stale price, rounding | Price convention detection, basis-point tolerance |
| `date_mismatch` | ~5% | Timezone T+1, holiday calendars, wrong T+ calc | Date proximity rules, settlement date recalc |
| `legal_entity` | ~4% | Booked under wrong entity | LEI-based resolution, entity hierarchy |
| `duplicate` | ~3% | Amendment created new record instead of updating | Timestamp comparison, duplicate detection |

## Data Files Reference

- `data/entity_map.csv` — LEI to legal/short/system name mapping (use for entity resolution)
- `data/facility_map.csv` — Internal facility ID to LoanX/CUSIP mapping (use for facility resolution)
- `data/trader_book.csv` — Trader booking records
- `data/sales_book.csv` — Sales allocation records
- `data/clearpar_records.csv` — ClearPar submission records
- `data/resolved_breaks.csv` — Ground truth: historical breaks with known correct resolutions

## Tips

- Read `resolved_breaks.csv` carefully — the `resolution_notes` field often reveals the pattern
- The entity_map and facility_map are your reference data — use them for lookups
- Start with high-confidence rules (exact lookups) before moving to fuzzy/heuristic rules
- When adding fuzzy matching, start with high thresholds (0.90+) and lower gradually
- Test edge cases: what happens with empty strings, None values, unicode?
- The `break_fields` column in resolved_breaks tells you exactly what went wrong
