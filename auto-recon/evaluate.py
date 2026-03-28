"""
evaluate.py — Evaluation harness for the trade reconciliation system.

Runs matcher + remediator against the ground truth (resolved_breaks.csv)
and outputs the key metrics that the autonomous agent optimizes.

Usage:
    python evaluate.py              # Full evaluation
    python evaluate.py --verbose    # Show per-break details

Metrics:
    match_rate          — % of known breaks where matcher correctly identified the break type
    false_positive_rate — % of clean trades incorrectly flagged as breaks
    auto_fix_rate       — % of breaks where remediator suggested a correct fix
    accuracy            — % of auto-fix suggestions that match the ground truth resolution
"""

import csv
import sys
import json
from pathlib import Path
from collections import Counter

# Import our modules
from matcher import (
    load_trader_book, load_sales_book, load_clearpar_records,
    load_entity_map, load_facility_map, load_resolved_breaks,
    match_trades, summarize_results,
)
from remediator import remediate_all_breaks, RemediationAction

DATA_DIR = Path(__file__).parent / "data"


# ---------------------------------------------------------------------------
# Evaluation Functions
# ---------------------------------------------------------------------------

def evaluate_matcher(
    match_results: list,
    resolved_breaks: list[dict],
) -> dict:
    """
    Evaluate how well the matcher identifies breaks.

    Returns:
        dict with match_rate, false_positive_rate, detection metrics per break type
    """
    # Build set of trade_ids that are known to have breaks
    known_break_trades = set()
    break_by_trade = {}
    for brk in resolved_breaks:
        tid = brk["trade_id"]
        known_break_trades.add(tid)
        break_by_trade[tid] = brk

    # Evaluate matcher results
    true_positives = 0   # correctly identified as broken
    false_positives = 0  # flagged as broken but actually clean
    false_negatives = 0  # missed a known break
    true_negatives = 0   # correctly identified as clean

    detection_by_type = Counter()
    missed_by_type = Counter()

    for result in match_results:
        tid = result.trade_id
        is_actually_broken = tid in known_break_trades
        flagged_as_broken = not result.matched

        if is_actually_broken and flagged_as_broken:
            true_positives += 1
            if tid in break_by_trade:
                detection_by_type[break_by_trade[tid]["break_type"]] += 1
        elif is_actually_broken and not flagged_as_broken:
            false_negatives += 1
            if tid in break_by_trade:
                missed_by_type[break_by_trade[tid]["break_type"]] += 1
        elif not is_actually_broken and flagged_as_broken:
            false_positives += 1
        else:
            true_negatives += 1

    total = len(match_results)
    total_breaks = len(resolved_breaks)

    # Match rate = what % of known breaks did we detect
    match_rate = true_positives / total_breaks if total_breaks > 0 else 0.0
    # False positive rate = what % of clean trades did we wrongly flag
    total_clean = true_negatives + false_positives
    false_positive_rate = false_positives / total_clean if total_clean > 0 else 0.0
    # Precision
    total_flagged = true_positives + false_positives
    precision = true_positives / total_flagged if total_flagged > 0 else 0.0

    return {
        "match_rate": match_rate,
        "false_positive_rate": false_positive_rate,
        "precision": precision,
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "true_negatives": true_negatives,
        "total_breaks": total_breaks,
        "detection_by_type": dict(detection_by_type),
        "missed_by_type": dict(missed_by_type),
    }


def evaluate_remediator(
    remediation_results: list[dict],
    resolved_breaks: list[dict],
) -> dict:
    """
    Evaluate how well the remediator fixes breaks.

    Compares suggested fixes against the ground truth resolutions.

    Returns:
        dict with auto_fix_rate, accuracy, per-type metrics
    """
    # Build ground truth lookup
    ground_truth = {}
    for brk in resolved_breaks:
        ground_truth[brk["break_id"]] = {
            "resolved_value": brk["resolved_value"],
            "resolution_action": brk["resolution_action"],
            "break_type": brk["break_type"],
        }

    total_breaks = len(remediation_results)
    auto_fixed = 0
    correct_fixes = 0
    wrong_fixes = 0
    escalated = 0
    skipped = 0

    fix_by_type = Counter()
    correct_by_type = Counter()
    wrong_by_type = Counter()

    details = []

    for rem in remediation_results:
        bid = rem["break_id"]
        gt = ground_truth.get(bid)
        bt = rem["break_type"]

        if rem["action"] == RemediationAction.AUTO_FIX:
            auto_fixed += 1
            fix_by_type[bt] += 1

            # Check if the suggested value matches ground truth
            suggested = rem["suggested_value"].strip()
            expected = gt["resolved_value"].strip() if gt else ""

            # Normalize for comparison
            is_correct = (
                suggested == expected
                or suggested.upper() == expected.upper()
                or (is_numeric(suggested) and is_numeric(expected)
                    and abs(float(suggested) - float(expected)) < 0.02)
            )

            if is_correct:
                correct_fixes += 1
                correct_by_type[bt] += 1
            else:
                wrong_fixes += 1
                wrong_by_type[bt] += 1
                details.append({
                    "break_id": bid,
                    "break_type": bt,
                    "suggested": suggested,
                    "expected": expected,
                    "rule": rem.get("rule_name", ""),
                })

        elif rem["action"] == RemediationAction.ESCALATE:
            escalated += 1
        else:
            skipped += 1

    auto_fix_rate = auto_fixed / total_breaks if total_breaks > 0 else 0.0
    accuracy = correct_fixes / auto_fixed if auto_fixed > 0 else 0.0

    return {
        "auto_fix_rate": auto_fix_rate,
        "accuracy": accuracy,
        "total_breaks": total_breaks,
        "auto_fixed": auto_fixed,
        "correct_fixes": correct_fixes,
        "wrong_fixes": wrong_fixes,
        "escalated": escalated,
        "skipped": skipped,
        "fix_by_type": dict(fix_by_type),
        "correct_by_type": dict(correct_by_type),
        "wrong_by_type": dict(wrong_by_type),
        "wrong_details": details,
    }


def is_numeric(s: str) -> bool:
    try:
        float(s)
        return True
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Combined Evaluation
# ---------------------------------------------------------------------------

def run_full_evaluation(verbose: bool = False) -> dict:
    """
    Run the complete evaluation pipeline.

    Returns the combined metrics dict.
    """
    # Load data
    trader = load_trader_book()
    sales = load_sales_book()
    clearpar = load_clearpar_records()
    entity_map = load_entity_map()
    facility_map = load_facility_map()
    resolved_breaks = load_resolved_breaks()

    # Run matcher
    match_results = match_trades(trader, sales, clearpar, entity_map, facility_map)
    matcher_metrics = evaluate_matcher(match_results, resolved_breaks)

    # Run remediator
    remediation_results = remediate_all_breaks(resolved_breaks)
    remediator_metrics = evaluate_remediator(remediation_results, resolved_breaks)

    # Combined metrics
    combined = {
        "matcher": matcher_metrics,
        "remediator": remediator_metrics,
        "summary": {
            "match_rate": matcher_metrics["match_rate"],
            "false_positive_rate": matcher_metrics["false_positive_rate"],
            "auto_fix_rate": remediator_metrics["auto_fix_rate"],
            "accuracy": remediator_metrics["accuracy"],
            "constraint_met": matcher_metrics["false_positive_rate"] < 0.001
                              and remediator_metrics["accuracy"] > 0.99,
        },
    }

    return combined


# ---------------------------------------------------------------------------
# Output Formatting
# ---------------------------------------------------------------------------

def print_results(metrics: dict, verbose: bool = False):
    """Print evaluation results in a clear format."""
    m = metrics["matcher"]
    r = metrics["remediator"]
    s = metrics["summary"]

    print("=" * 70)
    print("  TRADE RECONCILIATION EVALUATION RESULTS")
    print("=" * 70)

    print(f"\n--- MATCHER ---")
    print(f"  match_rate:          {s['match_rate']:.4f}  ({m['true_positives']}/{m['total_breaks']} breaks detected)")
    print(f"  false_positive_rate: {s['false_positive_rate']:.4f}  ({m['false_positives']} false alarms)")
    print(f"  precision:           {m['precision']:.4f}")

    print(f"\n--- REMEDIATOR ---")
    print(f"  auto_fix_rate:       {s['auto_fix_rate']:.4f}  ({r['auto_fixed']}/{r['total_breaks']} auto-fixed)")
    print(f"  accuracy:            {s['accuracy']:.4f}  ({r['correct_fixes']}/{r['auto_fixed']} correct)")
    print(f"  escalated:           {r['escalated']}")
    print(f"  wrong_fixes:         {r['wrong_fixes']}")

    print(f"\n--- CONSTRAINT CHECK ---")
    fp_ok = "PASS" if s["false_positive_rate"] < 0.001 else "FAIL"
    acc_ok = "PASS" if s["accuracy"] > 0.99 else "FAIL"
    print(f"  false_positive_rate < 0.1%:  {fp_ok} ({s['false_positive_rate']:.4f})")
    print(f"  accuracy > 99%:              {acc_ok} ({s['accuracy']:.4f})")

    if m.get("detection_by_type"):
        print(f"\n--- DETECTION BY BREAK TYPE ---")
        all_types = set(list(m["detection_by_type"].keys()) + list(m.get("missed_by_type", {}).keys()))
        for bt in sorted(all_types):
            detected = m["detection_by_type"].get(bt, 0)
            missed = m.get("missed_by_type", {}).get(bt, 0)
            total = detected + missed
            rate = detected / total if total > 0 else 0.0
            print(f"  {bt:25s} — {detected}/{total} detected ({rate:.0%})")

    if r.get("fix_by_type"):
        print(f"\n--- FIX RATE BY BREAK TYPE ---")
        for bt in sorted(r["fix_by_type"].keys()):
            attempted = r["fix_by_type"].get(bt, 0)
            correct = r["correct_by_type"].get(bt, 0)
            wrong = r["wrong_by_type"].get(bt, 0)
            acc = correct / attempted if attempted > 0 else 0.0
            print(f"  {bt:25s} — {attempted} attempted, {correct} correct ({acc:.0%})")

    if verbose and r.get("wrong_details"):
        print(f"\n--- WRONG FIXES (DETAILS) ---")
        for d in r["wrong_details"]:
            print(f"  [{d['break_type']}] {d['break_id']}: suggested='{d['suggested']}' expected='{d['expected']}' rule={d['rule']}")

    print(f"\n{'=' * 70}")

    # Print the key metrics in a grep-friendly format (for the agent)
    print(f"\nmatch_rate:          {s['match_rate']:.6f}")
    print(f"false_positive_rate: {s['false_positive_rate']:.6f}")
    print(f"auto_fix_rate:       {s['auto_fix_rate']:.6f}")
    print(f"accuracy:            {s['accuracy']:.6f}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    verbose = "--verbose" in sys.argv

    metrics = run_full_evaluation(verbose=verbose)
    print_results(metrics, verbose=verbose)

    # Also write metrics to JSON for programmatic access
    metrics_path = DATA_DIR / "eval_metrics.json"

    # Convert Counter objects for JSON serialization
    serializable = {
        "summary": metrics["summary"],
        "matcher": {k: v for k, v in metrics["matcher"].items()},
        "remediator": {k: v for k, v in metrics["remediator"].items()},
    }
    with open(metrics_path, "w") as f:
        json.dump(serializable, f, indent=2, default=str)
