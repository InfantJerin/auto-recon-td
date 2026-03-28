"""
remediator.py — Auto-remediation engine for trade reconciliation breaks.

THIS IS THE FILE THE AI AGENT MODIFIES (along with matcher.py).

Given a detected break, the remediator attempts to:
1. Classify the break type
2. Apply a fix rule to suggest the correct value
3. Return a remediation action (auto-fix, escalate, or skip)

The agent improves remediation by:
- Discovering new fix patterns from historical break data
- Building smarter heuristics for each break category
- Improving accuracy (correct fixes) while expanding coverage (more auto-fixes)

Evaluation metric: auto_fix_rate (% of breaks auto-resolved)
Constraint: accuracy > 99% (auto-fix must match ground truth resolution)
"""

import csv
from pathlib import Path
from difflib import SequenceMatcher

DATA_DIR = Path(__file__).parent / "data"


# ---------------------------------------------------------------------------
# Remediation Actions
# ---------------------------------------------------------------------------

class RemediationAction:
    """Represents a suggested fix for a break."""

    AUTO_FIX = "auto_fix"
    ESCALATE = "escalate"
    SKIP = "skip"

    def __init__(self, action: str, field: str, suggested_value: str,
                 confidence: float, rule_name: str, explanation: str):
        self.action = action
        self.field = field
        self.suggested_value = suggested_value
        self.confidence = confidence
        self.rule_name = rule_name
        self.explanation = explanation

    def to_dict(self) -> dict:
        return {
            "action": self.action,
            "field": self.field,
            "suggested_value": self.suggested_value,
            "confidence": self.confidence,
            "rule_name": self.rule_name,
            "explanation": self.explanation,
        }


# ---------------------------------------------------------------------------
# Reference Data
# ---------------------------------------------------------------------------

def load_entity_map() -> dict:
    """Load entity reference data for name resolution."""
    lei_to_legal = {}
    name_variants = {}  # normalized name -> legal name

    path = DATA_DIR / "entity_map.csv"
    with open(path) as f:
        for row in csv.DictReader(f):
            lei = row["lei"]
            legal = row["legal_name"]
            lei_to_legal[lei] = legal

            # Index all name variants
            for field in ["legal_name", "short_name", "system_name"]:
                normalized = row[field].strip().upper()
                name_variants[normalized] = legal

    return {"lei_to_legal": lei_to_legal, "name_variants": name_variants}


def load_facility_map() -> dict:
    """Load facility reference data for ID resolution."""
    fac_map = {}
    path = DATA_DIR / "facility_map.csv"
    with open(path) as f:
        for row in csv.DictReader(f):
            fac_map[row["facility_internal_id"]] = row
    return fac_map


# ---------------------------------------------------------------------------
# Remediation Rules
# ---------------------------------------------------------------------------

def remediate_counterparty_name(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    entity_map: dict,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: Try to resolve counterparty name mismatch via LEI/entity map lookup.

    The agent should improve this by adding:
    - Fuzzy matching against known entities
    - Substring/prefix matching
    - Common abbreviation handling (LLC, LP, Inc, Corp, etc.)
    """
    name_variants = entity_map["name_variants"]

    # Try exact lookup of each variant
    for value in [trader_value, sales_value, clearpar_value]:
        normalized = value.strip().upper()
        if normalized in name_variants:
            return RemediationAction(
                action=RemediationAction.AUTO_FIX,
                field="counterparty_name",
                suggested_value=name_variants[normalized],
                confidence=1.0,
                rule_name="exact_entity_lookup",
                explanation=f"Resolved '{value}' to '{name_variants[normalized]}' via entity map",
            )

    # If no exact match, escalate
    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="counterparty_name",
        suggested_value="",
        confidence=0.0,
        rule_name="no_match",
        explanation=f"Could not resolve: trader='{trader_value}', sales='{sales_value}', cp='{clearpar_value}'",
    )


def remediate_amount_mismatch(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: Simple check — if trader and ClearPar agree, trust them.

    The agent should improve this by adding:
    - Commission detection (diff == commission amount)
    - Partial allocation detection
    - Rounding tolerance (within $1)
    """
    try:
        t_amt = float(trader_value) if trader_value else 0
        s_amt = float(sales_value) if sales_value else 0
        c_amt = float(clearpar_value) if clearpar_value else 0
    except ValueError:
        return None

    # If trader and ClearPar agree, use that value
    if t_amt > 0 and c_amt > 0 and t_amt == c_amt:
        return RemediationAction(
            action=RemediationAction.AUTO_FIX,
            field="par_amount",
            suggested_value=str(t_amt),
            confidence=0.95,
            rule_name="trader_cp_agree",
            explanation=f"Trader ({t_amt}) and ClearPar ({c_amt}) agree; sales ({s_amt}) differs",
        )

    # Otherwise escalate
    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="par_amount",
        suggested_value="",
        confidence=0.0,
        rule_name="amount_mismatch_unresolved",
        explanation=f"Cannot auto-resolve: trader={t_amt}, sales={s_amt}, cp={c_amt}",
    )


def remediate_facility_id(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    facility_map: dict = None,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: Look up facility internal ID in reference data.

    The agent should improve this by adding:
    - CUSIP transposition detection
    - Issuer name + facility type composite matching
    """
    # If the sales value is an internal facility ID, look it up
    if sales_value in facility_map:
        fac = facility_map[sales_value]
        return RemediationAction(
            action=RemediationAction.AUTO_FIX,
            field="facility_id",
            suggested_value=fac["loanx_id"],
            confidence=0.9,
            rule_name="facility_map_lookup",
            explanation=f"Mapped internal ID '{sales_value}' to LoanX '{fac['loanx_id']}'",
        )

    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="facility_id",
        suggested_value="",
        confidence=0.0,
        rule_name="facility_id_unresolved",
        explanation=f"No mapping found for: trader='{trader_value}', sales='{sales_value}', cp='{clearpar_value}'",
    )


def remediate_price_mismatch(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: If two of three agree, use that value.

    The agent should improve this by adding:
    - Clean vs dirty price detection
    - Basis point tolerance (within 0.005)
    - Stale price detection via timestamp comparison
    """
    try:
        t_price = float(trader_value) if trader_value else 0
        s_price = float(sales_value) if sales_value else 0
        c_price = float(clearpar_value) if clearpar_value else 0
    except ValueError:
        return None

    # Two-of-three agree
    if t_price == s_price and t_price != c_price:
        return RemediationAction(
            action=RemediationAction.AUTO_FIX,
            field="trade_price",
            suggested_value=str(t_price),
            confidence=0.85,
            rule_name="two_of_three_price",
            explanation=f"Trader and sales agree ({t_price}), ClearPar differs ({c_price})",
        )
    if t_price == c_price and t_price != s_price:
        return RemediationAction(
            action=RemediationAction.AUTO_FIX,
            field="trade_price",
            suggested_value=str(t_price),
            confidence=0.85,
            rule_name="two_of_three_price",
            explanation=f"Trader and ClearPar agree ({t_price}), sales differs ({s_price})",
        )
    if s_price == c_price and s_price != t_price:
        return RemediationAction(
            action=RemediationAction.AUTO_FIX,
            field="trade_price",
            suggested_value=str(s_price),
            confidence=0.85,
            rule_name="two_of_three_price",
            explanation=f"Sales and ClearPar agree ({s_price}), trader differs ({t_price})",
        )

    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="trade_price",
        suggested_value="",
        confidence=0.0,
        rule_name="price_unresolved",
        explanation=f"All three differ: trader={t_price}, sales={s_price}, cp={c_price}",
    )


def remediate_date_mismatch(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: If two of three agree, use that value.

    The agent should improve this by adding:
    - T+1 timezone detection (dates differ by exactly 1 day)
    - T+7 vs T+10 settlement calculation check
    - Holiday calendar awareness
    """
    # Two-of-three agree
    if trader_value == sales_value and trader_value != clearpar_value:
        return RemediationAction(
            action=RemediationAction.AUTO_FIX,
            field="trade_date",
            suggested_value=trader_value,
            confidence=0.8,
            rule_name="two_of_three_date",
            explanation=f"Trader and sales agree ({trader_value}), ClearPar differs ({clearpar_value})",
        )

    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="trade_date",
        suggested_value="",
        confidence=0.0,
        rule_name="date_unresolved",
        explanation=f"Cannot auto-resolve: trader='{trader_value}', sales='{sales_value}', cp='{clearpar_value}'",
    )


def remediate_missing_submission(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: Identify what's missing and escalate.

    The agent could improve this by:
    - Auto-drafting ClearPar submissions from trader+sales data
    - Detecting patterns (e.g., always missing after 5pm trades)
    """
    missing_parts = []
    if trader_value == "MISSING":
        missing_parts.append("trader_booking")
    if sales_value == "MISSING":
        missing_parts.append("sales_allocation")
    if clearpar_value == "MISSING":
        missing_parts.append("clearpar_submission")

    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="missing_submission",
        suggested_value=",".join(missing_parts),
        confidence=0.5,
        rule_name="identify_missing",
        explanation=f"Missing: {', '.join(missing_parts)}",
    )


def remediate_legal_entity(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    entity_map: dict = None,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: If sales and ClearPar agree on entity, suggest correcting trader book.

    The agent should improve this by:
    - LEI-based entity resolution
    - Parent/subsidiary relationship awareness
    """
    if sales_value and clearpar_value and sales_value == clearpar_value:
        return RemediationAction(
            action=RemediationAction.AUTO_FIX,
            field="legal_entity",
            suggested_value=sales_value,
            confidence=0.9,
            rule_name="sales_cp_entity_agree",
            explanation=f"Sales and ClearPar agree on '{sales_value}'; trader has '{trader_value}'",
        )

    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="legal_entity",
        suggested_value="",
        confidence=0.0,
        rule_name="entity_unresolved",
        explanation=f"Entity mismatch: trader='{trader_value}', sales='{sales_value}', cp='{clearpar_value}'",
    )


def remediate_duplicate(
    trader_value: str,
    sales_value: str,
    clearpar_value: str,
    **kwargs,
) -> RemediationAction | None:
    """
    BASELINE: Flag the duplicate for cancellation.

    The agent should improve this by:
    - Detecting which record is the duplicate (newer timestamp = duplicate)
    - Auto-identifying amendment-created duplicates
    """
    if "," in trader_value:
        trade_ids = trader_value.split(",")
        if len(trade_ids) == 2:
            return RemediationAction(
                action=RemediationAction.ESCALATE,
                field="duplicate",
                suggested_value=f"Cancel {trade_ids[1].strip()}",
                confidence=0.7,
                rule_name="flag_duplicate",
                explanation=f"Duplicate detected: {trade_ids[0].strip()} (keep) and {trade_ids[1].strip()} (cancel)",
            )

    return RemediationAction(
        action=RemediationAction.ESCALATE,
        field="duplicate",
        suggested_value="",
        confidence=0.0,
        rule_name="duplicate_unresolved",
        explanation=f"Potential duplicate but cannot determine which to cancel",
    )


# ---------------------------------------------------------------------------
# Remediation Router
# ---------------------------------------------------------------------------

REMEDIATORS = {
    "counterparty_name": remediate_counterparty_name,
    "amount_mismatch": remediate_amount_mismatch,
    "facility_id": remediate_facility_id,
    "price_mismatch": remediate_price_mismatch,
    "date_mismatch": remediate_date_mismatch,
    "missing_submission": remediate_missing_submission,
    "legal_entity": remediate_legal_entity,
    "duplicate": remediate_duplicate,
}


def remediate_break(break_record: dict, entity_map: dict, facility_map: dict) -> RemediationAction | None:
    """
    Route a break record to the appropriate remediation function.

    Args:
        break_record: A row from resolved_breaks.csv
        entity_map: Entity reference data
        facility_map: Facility reference data

    Returns:
        A RemediationAction with the suggested fix, or None if no rule applies.
    """
    break_type = break_record["break_type"]

    remediate_fn = REMEDIATORS.get(break_type)
    if not remediate_fn:
        return None

    return remediate_fn(
        trader_value=break_record.get("trader_value", ""),
        sales_value=break_record.get("sales_value", ""),
        clearpar_value=break_record.get("clearpar_value", ""),
        entity_map=entity_map,
        facility_map=facility_map,
    )


# ---------------------------------------------------------------------------
# Batch Remediation
# ---------------------------------------------------------------------------

def remediate_all_breaks(breaks: list[dict]) -> list[dict]:
    """
    Run remediation on all breaks. Returns list of dicts with remediation results.
    """
    entity_map = load_entity_map()
    facility_map = load_facility_map()

    results = []
    for brk in breaks:
        action = remediate_break(brk, entity_map, facility_map)
        result = {
            "break_id": brk["break_id"],
            "break_type": brk["break_type"],
            "trade_id": brk["trade_id"],
        }
        if action:
            result.update(action.to_dict())
        else:
            result.update({
                "action": "skip",
                "field": "",
                "suggested_value": "",
                "confidence": 0.0,
                "rule_name": "no_rule",
                "explanation": f"No remediation rule for break type '{brk['break_type']}'",
            })
        results.append(result)

    return results


# ---------------------------------------------------------------------------
# Main (for standalone testing)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Loading breaks...")
    breaks = []
    with open(DATA_DIR / "resolved_breaks.csv") as f:
        breaks = list(csv.DictReader(f))

    print(f"  {len(breaks)} breaks loaded")

    print("\nRunning remediator...")
    results = remediate_all_breaks(breaks)

    # Summary
    auto_fixed = sum(1 for r in results if r["action"] == RemediationAction.AUTO_FIX)
    escalated = sum(1 for r in results if r["action"] == RemediationAction.ESCALATE)
    skipped = sum(1 for r in results if r["action"] == "skip")

    print(f"\nResults:")
    print(f"  Auto-fixed: {auto_fixed} ({auto_fixed/len(results):.1%})")
    print(f"  Escalated:  {escalated} ({escalated/len(results):.1%})")
    print(f"  Skipped:    {skipped} ({skipped/len(results):.1%})")

    # Per-type breakdown
    from collections import Counter
    type_actions = {}
    for r in results:
        bt = r["break_type"]
        if bt not in type_actions:
            type_actions[bt] = Counter()
        type_actions[bt][r["action"]] += 1

    print(f"\nPer-type breakdown:")
    for bt, actions in sorted(type_actions.items()):
        parts = ", ".join(f"{a}: {c}" for a, c in actions.most_common())
        print(f"  {bt:25s} — {parts}")
