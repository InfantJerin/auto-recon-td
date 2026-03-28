"""
matcher.py — Trade reconciliation matching engine.

THIS IS THE FILE THE AI AGENT MODIFIES.

The matcher takes records from three sources (trader book, sales book, ClearPar)
and attempts to match them into reconciled trade groups. Each group should contain
one trader record, one or more sales allocations, and one ClearPar record.

The agent improves matching by:
- Adding fuzzy matching logic
- Improving composite key construction
- Adding tolerance-based numeric matching
- Building entity normalization rules
- Handling edge cases for each break type

Evaluation metric: match_rate (% of known breaks correctly matched)
Constraint: false_positive_rate < 0.1%
"""

import csv
from pathlib import Path
from difflib import SequenceMatcher

DATA_DIR = Path(__file__).parent / "data"


# ---------------------------------------------------------------------------
# Reference Data Loaders
# ---------------------------------------------------------------------------

def load_entity_map(path: Path = DATA_DIR / "entity_map.csv") -> dict:
    """Load LEI -> entity name mapping."""
    lei_to_name = {}
    name_to_lei = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            lei_to_name[row["lei"]] = row["legal_name"]
            name_to_lei[row["legal_name"].upper()] = row["lei"]
            name_to_lei[row["short_name"].upper()] = row["lei"]
            name_to_lei[row["system_name"].upper()] = row["lei"]
    return {"lei_to_name": lei_to_name, "name_to_lei": name_to_lei}


def load_facility_map(path: Path = DATA_DIR / "facility_map.csv") -> dict:
    """Load facility internal ID -> LoanX/CUSIP mapping."""
    fac_map = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            fac_map[row["facility_internal_id"]] = {
                "loanx_id": row["loanx_id"],
                "cusip": row["cusip"],
                "issuer_name": row["issuer_name"],
                "facility_type": row["facility_type"],
            }
    return fac_map


# ---------------------------------------------------------------------------
# Data Loaders
# ---------------------------------------------------------------------------

def load_trader_book(path: Path = DATA_DIR / "trader_book.csv") -> list[dict]:
    with open(path) as f:
        return list(csv.DictReader(f))


def load_sales_book(path: Path = DATA_DIR / "sales_book.csv") -> list[dict]:
    with open(path) as f:
        return list(csv.DictReader(f))


def load_clearpar_records(path: Path = DATA_DIR / "clearpar_records.csv") -> list[dict]:
    with open(path) as f:
        return list(csv.DictReader(f))


def load_resolved_breaks(path: Path = DATA_DIR / "resolved_breaks.csv") -> list[dict]:
    with open(path) as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------
# Matching Utilities
# ---------------------------------------------------------------------------

def normalize_name(name: str) -> str:
    """Basic name normalization."""
    return name.strip().upper()


def fuzzy_match_score(a: str, b: str) -> float:
    """Return similarity ratio between two strings (0.0 - 1.0)."""
    return SequenceMatcher(None, normalize_name(a), normalize_name(b)).ratio()


def amounts_match(a: float, b: float, tolerance: float = 0.0) -> bool:
    """Check if two amounts match within tolerance."""
    return abs(a - b) <= tolerance


def dates_match(a: str, b: str) -> bool:
    """Check if two date strings match exactly."""
    return a.strip() == b.strip()


# ---------------------------------------------------------------------------
# Matching Engine
# ---------------------------------------------------------------------------

class MatchResult:
    """Represents the result of matching a single trade across systems."""

    def __init__(self, trade_id: str):
        self.trade_id = trade_id
        self.trader_record = None
        self.sales_records = []
        self.clearpar_record = None
        self.matched = False
        self.match_confidence = 0.0
        self.break_fields = []
        self.match_method = "none"

    def to_dict(self) -> dict:
        return {
            "trade_id": self.trade_id,
            "matched": self.matched,
            "match_confidence": self.match_confidence,
            "break_fields": ",".join(self.break_fields),
            "match_method": self.match_method,
            "num_sales_allocs": len(self.sales_records),
            "has_trader": self.trader_record is not None,
            "has_clearpar": self.clearpar_record is not None,
        }


def build_trader_index(trader_book: list[dict]) -> dict:
    """Index trader records by trade_id and facility_internal_id."""
    by_trade_id = {}
    by_facility = {}
    for row in trader_book:
        by_trade_id[row["trade_id"]] = row
        fid = row["facility_internal_id"]
        by_facility.setdefault(fid, []).append(row)
    return {"by_trade_id": by_trade_id, "by_facility": by_facility}


def build_sales_index(sales_book: list[dict]) -> dict:
    """Index sales records by parent_trade_id and facility_internal_id."""
    by_parent = {}
    by_facility = {}
    for row in sales_book:
        pid = row["parent_trade_id"]
        by_parent.setdefault(pid, []).append(row)
        fid = row["facility_internal_id"]
        by_facility.setdefault(fid, []).append(row)
    return {"by_parent": by_parent, "by_facility": by_facility}


def build_clearpar_index(clearpar_records: list[dict]) -> dict:
    """Index ClearPar records by various keys."""
    by_cp_id = {}
    by_loanx = {}
    by_cusip = {}
    for row in clearpar_records:
        by_cp_id[row["clearpar_trade_id"]] = row
        if row["loanx_id"]:
            by_loanx.setdefault(row["loanx_id"], []).append(row)
        if row["cusip"]:
            by_cusip.setdefault(row["cusip"], []).append(row)
    return {"by_cp_id": by_cp_id, "by_loanx": by_loanx, "by_cusip": by_cusip}


def match_trades(
    trader_book: list[dict],
    sales_book: list[dict],
    clearpar_records: list[dict],
    entity_map: dict,
    facility_map: dict,
) -> list[MatchResult]:
    """
    Main matching function. Attempts to reconcile trades across all three books.

    BASELINE IMPLEMENTATION: Exact match only on trade_id / parent_trade_id linkage.
    The AI agent will improve this by adding fuzzy matching, tolerance-based
    comparisons, entity normalization, etc.
    """

    trader_idx = build_trader_index(trader_book)
    sales_idx = build_sales_index(sales_book)
    cp_idx = build_clearpar_index(clearpar_records)

    results = []

    # --- Pass 1: Exact match via trade_id linkage ---
    # For each trader record, find sales allocations by parent_trade_id
    # and ClearPar records by facility (loanx_id or cusip)
    matched_cp_ids = set()
    matched_trader_ids = set()

    for trader_row in trader_book:
        tid = trader_row["trade_id"]
        result = MatchResult(tid)
        result.trader_record = trader_row

        # Find sales allocations for this trade
        sales_allocs = sales_idx["by_parent"].get(tid, [])
        result.sales_records = sales_allocs

        # Find ClearPar match by loanx_id + amount + date
        loanx = trader_row.get("loanx_id", "")
        cp_candidates = cp_idx["by_loanx"].get(loanx, [])

        best_cp = None
        for cp in cp_candidates:
            if cp["clearpar_trade_id"] in matched_cp_ids:
                continue
            # Exact match on par amount and trade date
            try:
                trader_amt = float(trader_row["par_amount"])
                cp_amt = float(cp["par_amount"])
            except (ValueError, TypeError):
                continue

            if (trader_amt == cp_amt
                and trader_row["trade_date"] == cp["trade_date"]):
                best_cp = cp
                break

        if best_cp:
            result.clearpar_record = best_cp
            matched_cp_ids.add(best_cp["clearpar_trade_id"])

        # Determine match status
        breaks = []

        if result.clearpar_record:
            cp = result.clearpar_record
            # Check counterparty name
            trader_cpty = normalize_name(trader_row.get("counterparty_name", ""))
            cp_buyer = normalize_name(cp.get("buyer_legal_name", ""))
            if trader_cpty != cp_buyer:
                breaks.append("counterparty_name")

            # Check amount
            try:
                t_amt = float(trader_row["par_amount"])
                c_amt = float(cp["par_amount"])
                if t_amt != c_amt:
                    breaks.append("par_amount")
            except (ValueError, TypeError):
                breaks.append("par_amount")

            # Check price
            try:
                t_price = float(trader_row["trade_price"])
                c_price = float(cp["trade_price"])
                if t_price != c_price:
                    breaks.append("trade_price")
            except (ValueError, TypeError):
                breaks.append("trade_price")

            # Check dates
            if trader_row["trade_date"] != cp["trade_date"]:
                breaks.append("trade_date")
            if trader_row["settlement_date"] != cp["expected_settlement_date"]:
                breaks.append("settlement_date")

        # Check sales vs trader amounts
        if sales_allocs:
            total_allocated = sum(float(s["allocated_amount"]) for s in sales_allocs)
            try:
                trader_amt = float(trader_row["par_amount"])
                if total_allocated != trader_amt:
                    breaks.append("allocation_amount")
            except (ValueError, TypeError):
                breaks.append("allocation_amount")

        if not result.clearpar_record:
            breaks.append("missing_clearpar")

        if not sales_allocs:
            breaks.append("missing_sales")

        result.break_fields = breaks
        result.matched = len(breaks) == 0
        result.match_confidence = 1.0 if result.matched else max(0.0, 1.0 - len(breaks) * 0.2)
        result.match_method = "exact_trade_id" if result.matched else "partial"

        matched_trader_ids.add(tid)
        results.append(result)

    # --- Check for ClearPar records with no trader match ---
    for cp_row in clearpar_records:
        if cp_row["clearpar_trade_id"] not in matched_cp_ids:
            result = MatchResult(f"unmatched_cp_{cp_row['clearpar_trade_id']}")
            result.clearpar_record = cp_row
            result.break_fields = ["missing_trader"]
            result.matched = False
            result.match_confidence = 0.0
            result.match_method = "none"
            results.append(result)

    return results


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def summarize_results(results: list[MatchResult]) -> dict:
    """Compute summary statistics from match results."""
    total = len(results)
    matched = sum(1 for r in results if r.matched)
    unmatched = total - matched

    # Break field frequency
    break_freq = {}
    for r in results:
        for bf in r.break_fields:
            break_freq[bf] = break_freq.get(bf, 0) + 1

    return {
        "total_records": total,
        "matched": matched,
        "unmatched": unmatched,
        "match_rate": matched / total if total > 0 else 0.0,
        "break_frequency": break_freq,
    }


# ---------------------------------------------------------------------------
# Main (for standalone testing)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Loading data...")
    trader = load_trader_book()
    sales = load_sales_book()
    clearpar = load_clearpar_records()
    entity_map = load_entity_map()
    facility_map = load_facility_map()

    print(f"  Trader book:     {len(trader)} records")
    print(f"  Sales book:      {len(sales)} records")
    print(f"  ClearPar:        {len(clearpar)} records")

    print("\nRunning matcher...")
    results = match_trades(trader, sales, clearpar, entity_map, facility_map)
    summary = summarize_results(results)

    print(f"\nResults:")
    print(f"  Total:    {summary['total_records']}")
    print(f"  Matched:  {summary['matched']}")
    print(f"  Breaks:   {summary['unmatched']}")
    print(f"  Rate:     {summary['match_rate']:.1%}")

    print(f"\nBreak frequency:")
    for field, count in sorted(summary["break_frequency"].items(), key=lambda x: -x[1]):
        print(f"  {field:25s} — {count}")
