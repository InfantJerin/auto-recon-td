"""
prepare.py — Synthetic data generator and evaluation utilities for loan trade reconciliation.

Generates realistic trader_book, sales_book, clearpar_records, and resolved_breaks CSVs
with intentional break patterns that mirror real-world syndicated loan settlement failures.

Usage:
    python prepare.py              # Generate all data files in data/
    python prepare.py --num-trades 500  # Generate 500 base trades (default: 200)
    python prepare.py --break-rate 0.4  # 40% of trades will have breaks (default: 0.35)
    python prepare.py --seed 42         # Reproducible generation
"""

import csv
import os
import random
import string
import argparse
from datetime import datetime, timedelta
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).parent / "data"

# Realistic entity names — used to create counterparty/naming mismatches
BORROWERS = [
    ("Acme Corporation", "ACME CORP", "Acme Corp.", "ACM"),
    ("Beacon Health Systems", "BEACON HEALTH SYS", "Beacon Health Systems Inc.", "BHS"),
    ("Citadel Industries LLC", "CITADEL IND", "Citadel Industries", "CTD"),
    ("Delta Air Solutions", "DELTA AIR SOL", "Delta Air Solutions Inc.", "DAS"),
    ("Evergreen Packaging Co", "EVERGREEN PKG", "Evergreen Packaging Company", "EVG"),
    ("Falcon Energy Partners", "FALCON ENERGY", "Falcon Energy Partners LP", "FEP"),
    ("Guardian Media Group", "GUARDIAN MEDIA", "Guardian Media Group Inc.", "GMG"),
    ("Horizon Therapeutics", "HORIZON THERA", "Horizon Therapeutics PLC", "HTX"),
    ("Ironclad Software Inc", "IRONCLAD SW", "Ironclad Software", "ICS"),
    ("Jasper Mining Corp", "JASPER MINING", "Jasper Mining Corporation", "JMC"),
    ("Keystone Logistics", "KEYSTONE LOG", "Keystone Logistics LLC", "KSL"),
    ("Lakeview Properties", "LAKEVIEW PROP", "Lakeview Properties REIT", "LVP"),
    ("Monarch Foods Inc", "MONARCH FOODS", "Monarch Foods Incorporated", "MFI"),
    ("Neptune Offshore Ltd", "NEPTUNE OFSH", "Neptune Offshore Limited", "NOL"),
    ("Oakridge Financial", "OAKRIDGE FIN", "Oakridge Financial Corp", "OFC"),
]

BUYER_ENTITIES = [
    ("BlueStar Capital Mgmt LLC", "BlueStar Capital", "BLUESTAR CAP MGMT", "5493001KJTIIGC8Y1R12"),
    ("Pinnacle Asset Management", "Pinnacle AM", "PINNACLE ASSET MGMT", "7245009MFXLABCDN3T55"),
    ("Redwood Credit Partners LP", "Redwood Credit", "REDWOOD CREDIT PRTNRS", "2138004WNXYZ8RFGH901"),
    ("Sterling Investment Group", "Sterling Inv", "STERLING INV GRP", "9845001PQRST2UVWX334"),
    ("Vanguard CLO Management", "Vanguard CLO", "VANGUARD CLO MGMT", "3496002ABCDE6FGHJ778"),
    ("Atlas Credit Opportunities", "Atlas Credit", "ATLAS CREDIT OPP", "6127003LMNOP4QRST112"),
    ("Cascade Capital Advisors", "Cascade Cap", "CASCADE CAP ADVISORS", "8834005UVWXY1ZABC556"),
    ("Driftwood Partners LLC", "Driftwood Prtnrs", "DRIFTWOOD PARTNERS", "1145006DEFGH7IJKL990"),
    ("Ember Fixed Income Fund", "Ember FI", "EMBER FIXED INCOME", "4478008MNOPQ3RSTU224"),
    ("Fortress Loan Partners", "Fortress Loan", "FORTRESS LOAN PRTNRS", "6619009VWXYZ5ABCD668"),
]

SELLER_ENTITIES = [
    ("Goldman Sachs Lending Partners LLC", "GS Lending", "GOLDMAN SACHS LEND", "784500A4KRMB29H5GX07"),
    ("JPMorgan Chase Bank NA", "JPM Chase", "JPMORGAN CHASE BANK", "7H6GLXDRUGQFU57RNE97"),
    ("Bank of America NA", "BofA", "BANK OF AMERICA NA", "9DID5KZESBER6528FH73"),
    ("Citibank NA", "Citi", "CITIBANK NA", "E57ODZWZ7FF32TWEFA76"),
    ("Morgan Stanley Senior Funding", "MS Senior Funding", "MORGAN STANLEY SR FDG", "I7331LVCZKWKX5T7XV54"),
    ("Barclays Bank PLC", "Barclays", "BARCLAYS BANK PLC", "G5GSEF7VJP5I7OUK5573"),
    ("Credit Suisse AG NY Branch", "CS NY", "CREDIT SUISSE AG NY", "ANGGYXNX0JLX3X63JN86"),
    ("Deutsche Bank AG NY Branch", "DB NY", "DEUTSCHE BANK AG NY", "7LTWFZYICNSX8D621K86"),
    ("Wells Fargo Bank NA", "Wells Fargo", "WELLS FARGO BANK NA", "KB1H1DSPRFMYMCUFXT09"),
    ("UBS AG Stamford Branch", "UBS Stamford", "UBS AG STAMFORD", "BFM8T61CT2L1QCEMIK50"),
]

AGENT_BANKS = [
    "JPMorgan Chase Bank NA",
    "Bank of America NA",
    "Citibank NA",
    "Wells Fargo Bank NA",
    "US Bank NA",
]

FACILITY_TYPES = ["Term Loan A", "Term Loan B", "Revolver", "Delayed Draw TL", "Second Lien TL"]
DESKS = ["US_LOAN_TRADING", "CLO_DESK", "DISTRESSED_DESK", "FLOW_TRADING"]
BOOKS = ["FLOW_LOANS_1", "FLOW_LOANS_2", "CLO_WAREHOUSE", "PROP_LOANS"]
STRATEGIES = ["SECONDARY_FLOW", "RELATIVE_VALUE", "PRIMARY_ALLOC", "DISTRESSED_OPP"]

BREAK_TYPES = [
    "counterparty_name",   # ~30% of breaks
    "amount_mismatch",     # ~25%
    "facility_id",         # ~15%
    "missing_submission",  # ~10%
    "price_mismatch",      # ~8%
    "date_mismatch",       # ~5%
    "legal_entity",        # ~4%
    "duplicate",           # ~3%
]

BREAK_WEIGHTS = [0.30, 0.25, 0.15, 0.10, 0.08, 0.05, 0.04, 0.03]

# Salesperson and trader IDs
TRADERS = ["JSMITH", "KPATEL", "LWONG", "MCHEN", "RJOHNSON", "TBROWN", "AGARCIA", "DKIM"]
SALESPEOPLE = ["MJONES", "SLEE", "BWILSON", "NGUPTA", "PHARRIS", "CWHITE", "DMARTIN", "EROBERTS"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def random_id(prefix: str, length: int = 6) -> str:
    return f"{prefix}-{random.randint(10**(length-1), 10**length - 1)}"


def random_loanx_id() -> str:
    return f"LX{random.randint(100000, 999999)}"


def random_cusip() -> str:
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choices(chars, k=9))


def random_date_in_range(start: datetime, end: datetime) -> datetime:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, max(delta, 1)))


def add_business_days(dt: datetime, days: int) -> datetime:
    """Add business days (skip weekends)."""
    current = dt
    added = 0
    while added < days:
        current += timedelta(days=1)
        if current.weekday() < 5:  # Mon-Fri
            added += 1
    return current


# ---------------------------------------------------------------------------
# Trade Generator
# ---------------------------------------------------------------------------

def generate_base_trades(num_trades: int, seed: int) -> list[dict]:
    """Generate clean base trades with consistent data across all three books."""
    random.seed(seed)
    trades = []

    start_date = datetime(2026, 1, 5)
    end_date = datetime(2026, 3, 25)

    for i in range(num_trades):
        borrower_variants = random.choice(BORROWERS)
        borrower_canonical = borrower_variants[0]
        buyer = random.choice(BUYER_ENTITIES)
        seller = random.choice(SELLER_ENTITIES)
        agent_bank = random.choice(AGENT_BANKS)

        facility_type = random.choice(FACILITY_TYPES)
        loanx_id = random_loanx_id()
        cusip = random_cusip()
        facility_internal_id = random_id("FAC")

        trade_date = random_date_in_range(start_date, end_date)
        settlement_date = add_business_days(trade_date, 7)

        par_amount = round(random.choice([1, 2, 5, 10, 15, 20, 25, 50]) * 1_000_000, 2)
        trade_price = round(random.uniform(90.0, 101.0), 3)
        accrued_interest = round(par_amount * random.uniform(0.001, 0.008), 2)
        settlement_amount = round(par_amount * (trade_price / 100) + accrued_interest, 2)
        commission = round(par_amount * random.uniform(0.001, 0.005), 2)

        # Block trade: ~30% chance
        is_block = random.random() < 0.30
        num_allocations = random.randint(2, 5) if is_block else 1

        trade_id = random_id("LN-2026")
        clearpar_trade_id = random_id("CP-2026")

        booking_hour = random.randint(8, 17)
        booking_minute = random.randint(0, 59)
        trader_booking_ts = trade_date.replace(hour=booking_hour, minute=booking_minute)
        # Sales typically books 30min to 2hrs after trader
        sales_delay_min = random.randint(30, 120)
        sales_booking_ts = trader_booking_ts + timedelta(minutes=sales_delay_min)
        # ClearPar submission usually within hours of booking
        cp_delay_min = random.randint(60, 240)
        cp_submission_ts = trader_booking_ts + timedelta(minutes=cp_delay_min)

        trade = {
            # Identifiers
            "trade_id": trade_id,
            "clearpar_trade_id": clearpar_trade_id,
            "loanx_id": loanx_id,
            "cusip": cusip,
            "facility_internal_id": facility_internal_id,

            # Borrower / Facility
            "borrower_canonical": borrower_canonical,
            "borrower_variants": borrower_variants,
            "facility_type": facility_type,
            "facility_name": f"{borrower_canonical} {facility_type}",

            # Counterparties
            "buyer_legal_name": buyer[0],
            "buyer_short_name": buyer[1],
            "buyer_system_name": buyer[2],
            "buyer_lei": buyer[3],
            "seller_legal_name": seller[0],
            "seller_short_name": seller[1],
            "seller_system_name": seller[2],
            "seller_lei": seller[3],
            "agent_bank": agent_bank,

            # Economics
            "par_amount": par_amount,
            "trade_price": trade_price,
            "accrued_interest": accrued_interest,
            "settlement_amount": settlement_amount,
            "commission": commission,
            "currency": "USD",

            # Dates
            "trade_date": trade_date,
            "settlement_date": settlement_date,

            # Booking info
            "trader_id": random.choice(TRADERS),
            "desk": random.choice(DESKS),
            "book": random.choice(BOOKS),
            "strategy": random.choice(STRATEGIES),
            "sales_person_id": random.choice(SALESPEOPLE),

            # Block / Allocation
            "is_block": is_block,
            "num_allocations": num_allocations,

            # Timestamps
            "trader_booking_ts": trader_booking_ts,
            "sales_booking_ts": sales_booking_ts,
            "cp_submission_ts": cp_submission_ts,

            # Will be set during break injection
            "break_type": None,
            "has_break": False,
        }
        trades.append(trade)

    return trades


# ---------------------------------------------------------------------------
# Break Injection
# ---------------------------------------------------------------------------

def inject_breaks(trades: list[dict], break_rate: float) -> list[dict]:
    """Inject realistic break patterns into a subset of trades."""
    num_breaks = int(len(trades) * break_rate)
    break_indices = random.sample(range(len(trades)), num_breaks)

    # Assign break types according to frequency distribution
    break_assignments = random.choices(BREAK_TYPES, weights=BREAK_WEIGHTS, k=num_breaks)

    for idx, break_type in zip(break_indices, break_assignments):
        trades[idx]["has_break"] = True
        trades[idx]["break_type"] = break_type

    return trades


def apply_counterparty_name_break(trade: dict) -> dict:
    """Simulate counterparty naming mismatch across systems."""
    # Trader uses short name, ClearPar has legal name, sales has yet another variant
    variation = random.choice(["truncated", "abbreviated", "legal_vs_short", "typo"])
    original_buyer = trade["buyer_legal_name"]

    if variation == "truncated":
        # ClearPar truncates at 30 chars (simulating a system limitation)
        trade["_cp_buyer_name"] = original_buyer[:30]
        trade["_break_detail"] = f"ClearPar truncated buyer name to 30 chars"
    elif variation == "abbreviated":
        # Trader used abbreviated form
        trade["_trader_cpty_name"] = trade["buyer_short_name"]
        trade["_break_detail"] = f"Trader used short name '{trade['buyer_short_name']}' vs legal '{original_buyer}'"
    elif variation == "legal_vs_short":
        # Sales has system name (all caps), ClearPar has legal name
        trade["_sales_client_name"] = trade["buyer_system_name"]
        trade["_break_detail"] = f"Sales system name '{trade['buyer_system_name']}' vs legal '{original_buyer}'"
    elif variation == "typo":
        # Simple typo in one system
        name = original_buyer
        pos = random.randint(3, len(name) - 2)
        typo_name = name[:pos] + random.choice(string.ascii_lowercase) + name[pos+1:]
        trade["_cp_buyer_name"] = typo_name
        trade["_break_detail"] = f"Typo in ClearPar: '{typo_name}' vs '{original_buyer}'"

    trade["_resolution"] = original_buyer
    return trade


def apply_amount_mismatch_break(trade: dict) -> dict:
    """Simulate amount discrepancies."""
    variation = random.choice(["commission_netted", "partial_allocation", "rounding"])

    if variation == "commission_netted":
        # Sales submitted net amount (after commission) instead of gross par
        trade["_sales_amount"] = trade["par_amount"] - trade["commission"]
        trade["_break_detail"] = f"Sales netted commission: {trade['_sales_amount']} vs par {trade['par_amount']}"
        trade["_resolution"] = str(trade["par_amount"])
    elif variation == "partial_allocation":
        # Only partial allocation made (common with block trades)
        pct = random.choice([0.5, 0.6, 0.75, 0.8, 0.9])
        trade["_sales_amount"] = round(trade["par_amount"] * pct, 2)
        trade["_break_detail"] = f"Partial allocation: {pct*100}% of par allocated"
        trade["_resolution"] = str(trade["par_amount"])
    elif variation == "rounding":
        # Rounding difference (pennies)
        offset = random.choice([0.01, -0.01, 0.10, -0.10, 1.00, -1.00])
        trade["_cp_amount"] = trade["par_amount"] + offset
        trade["_break_detail"] = f"Rounding: ClearPar has {trade['_cp_amount']} vs {trade['par_amount']}"
        trade["_resolution"] = str(trade["par_amount"])

    return trade


def apply_facility_id_break(trade: dict) -> dict:
    """Simulate facility identifier mismatches."""
    variation = random.choice(["missing_loanx", "wrong_cusip", "internal_only"])

    if variation == "missing_loanx":
        trade["_cp_loanx_id"] = ""
        trade["_break_detail"] = "ClearPar missing LoanX ID"
        trade["_resolution"] = trade["loanx_id"]
    elif variation == "wrong_cusip":
        # Transposed digits in CUSIP
        cusip = trade["cusip"]
        if len(cusip) >= 4:
            wrong_cusip = cusip[:2] + cusip[3] + cusip[2] + cusip[4:]
            trade["_cp_cusip"] = wrong_cusip
            trade["_break_detail"] = f"Transposed CUSIP: '{wrong_cusip}' vs '{cusip}'"
            trade["_resolution"] = cusip
    elif variation == "internal_only":
        # Trader only has internal ID, no LoanX/CUSIP match possible
        trade["_trader_loanx"] = ""
        trade["_trader_cusip"] = ""
        trade["_break_detail"] = "Trader book has only internal facility ID, no LoanX/CUSIP"
        trade["_resolution"] = trade["loanx_id"]

    return trade


def apply_missing_submission_break(trade: dict) -> dict:
    """Simulate one-sided submission to ClearPar."""
    variation = random.choice(["no_cp_record", "no_trader_booking", "no_sales_allocation"])

    if variation == "no_cp_record":
        trade["_missing"] = "clearpar"
        trade["_break_detail"] = "No ClearPar submission — trade only in internal books"
        trade["_resolution"] = "Submit to ClearPar"
    elif variation == "no_trader_booking":
        trade["_missing"] = "trader"
        trade["_break_detail"] = "ClearPar record exists but no trader booking found"
        trade["_resolution"] = "Book in trading system"
    elif variation == "no_sales_allocation":
        trade["_missing"] = "sales"
        trade["_break_detail"] = "Trader booked, ClearPar matched, but no sales allocation"
        trade["_resolution"] = "Create sales allocation"

    return trade


def apply_price_mismatch_break(trade: dict) -> dict:
    """Simulate price discrepancies."""
    variation = random.choice(["clean_vs_dirty", "stale_price", "basis_point_diff"])

    if variation == "clean_vs_dirty":
        # ClearPar shows price including accrued, trader has clean price
        dirty_price = round(trade["trade_price"] + (trade["accrued_interest"] / trade["par_amount"]) * 100, 3)
        trade["_cp_price"] = dirty_price
        trade["_break_detail"] = f"Clean ({trade['trade_price']}) vs dirty ({dirty_price}) price"
        trade["_resolution"] = str(trade["trade_price"])
    elif variation == "stale_price":
        # Price was amended but one system not updated
        old_price = round(trade["trade_price"] - random.uniform(0.125, 0.500), 3)
        trade["_trader_price"] = old_price
        trade["_break_detail"] = f"Stale price in trader book: {old_price} vs current {trade['trade_price']}"
        trade["_resolution"] = str(trade["trade_price"])
    elif variation == "basis_point_diff":
        # Small basis-point rounding difference
        diff = random.choice([0.001, -0.001, 0.005, -0.005])
        trade["_cp_price"] = round(trade["trade_price"] + diff, 3)
        trade["_break_detail"] = f"Basis point diff: {trade['_cp_price']} vs {trade['trade_price']}"
        trade["_resolution"] = str(trade["trade_price"])

    return trade


def apply_date_mismatch_break(trade: dict) -> dict:
    """Simulate date discrepancies."""
    variation = random.choice(["timezone_t1", "holiday_settle", "wrong_settle_calc"])

    if variation == "timezone_t1":
        # Trade agreed after 5pm, one system logged as T, other as T+1
        trade["_cp_trade_date"] = trade["trade_date"] + timedelta(days=1)
        trade["_break_detail"] = f"Timezone: trader has {trade['trade_date'].date()}, ClearPar has {(trade['trade_date'] + timedelta(days=1)).date()}"
        trade["_resolution"] = str(trade["trade_date"].date())
    elif variation == "holiday_settle":
        # Different holiday calendar — settlement date off by 1
        trade["_cp_settle_date"] = trade["settlement_date"] + timedelta(days=1)
        trade["_break_detail"] = f"Holiday calendar: settle date {trade['settlement_date'].date()} vs {(trade['settlement_date'] + timedelta(days=1)).date()}"
        trade["_resolution"] = str(trade["settlement_date"].date())
    elif variation == "wrong_settle_calc":
        # Sales calculated T+10 instead of T+7
        wrong_settle = add_business_days(trade["trade_date"], 10)
        trade["_sales_settle_date"] = wrong_settle
        trade["_break_detail"] = f"Sales used T+10 ({wrong_settle.date()}) instead of T+7 ({trade['settlement_date'].date()})"
        trade["_resolution"] = str(trade["settlement_date"].date())

    return trade


def apply_legal_entity_break(trade: dict) -> dict:
    """Simulate legal entity / LEI mismatches."""
    # Booked under wrong entity — e.g., parent vs subsidiary
    other_seller = random.choice([s for s in SELLER_ENTITIES if s[0] != trade["seller_legal_name"]])
    trade["_trader_seller"] = other_seller[0]
    trade["_trader_seller_lei"] = other_seller[3]
    trade["_break_detail"] = f"Wrong entity: booked under '{other_seller[0]}' instead of '{trade['seller_legal_name']}'"
    trade["_resolution"] = trade["seller_legal_name"]
    return trade


def apply_duplicate_break(trade: dict) -> dict:
    """Simulate duplicate booking."""
    trade["_duplicate_trade_id"] = random_id("LN-2026")
    trade["_break_detail"] = f"Duplicate: original {trade['trade_id']} and duplicate {trade['_duplicate_trade_id']}"
    trade["_resolution"] = f"Cancel {trade['_duplicate_trade_id']}"
    return trade


BREAK_APPLIERS = {
    "counterparty_name": apply_counterparty_name_break,
    "amount_mismatch": apply_amount_mismatch_break,
    "facility_id": apply_facility_id_break,
    "missing_submission": apply_missing_submission_break,
    "price_mismatch": apply_price_mismatch_break,
    "date_mismatch": apply_date_mismatch_break,
    "legal_entity": apply_legal_entity_break,
    "duplicate": apply_duplicate_break,
}


# ---------------------------------------------------------------------------
# CSV Writers
# ---------------------------------------------------------------------------

def write_trader_book(trades: list[dict], path: Path):
    """Write trader_book.csv."""
    fieldnames = [
        "trade_id", "trader_id", "desk", "book", "strategy",
        "facility_internal_id", "loanx_id", "cusip", "issuer_name", "facility_type",
        "counterparty_name", "counterparty_id", "counterparty_lei",
        "buy_sell", "par_amount", "trade_price", "all_in_rate",
        "trade_date", "settlement_date", "trade_status", "currency",
        "settlement_type", "booking_timestamp", "last_modified", "comments",
    ]

    rows = []
    for t in trades:
        # Skip trades with missing_submission = trader
        if t.get("_missing") == "trader":
            continue

        # Apply break distortions
        cpty_name = t.get("_trader_cpty_name", t["buyer_short_name"])
        loanx = t.get("_trader_loanx", t["loanx_id"]) if "_trader_loanx" in t else t["loanx_id"]
        cusip = t.get("_trader_cusip", t["cusip"]) if "_trader_cusip" in t else t["cusip"]
        price = t.get("_trader_price", t["trade_price"])
        seller_name = t.get("_trader_seller", t["seller_legal_name"])

        # Duplicate break: add the duplicate row too
        rows_to_add = [t["trade_id"]]
        if t.get("_duplicate_trade_id"):
            rows_to_add.append(t["_duplicate_trade_id"])

        for tid in rows_to_add:
            spread_bps = random.choice([225, 275, 325, 375, 425, 475, 525])
            rows.append({
                "trade_id": tid,
                "trader_id": t["trader_id"],
                "desk": t["desk"],
                "book": t["book"],
                "strategy": t["strategy"],
                "facility_internal_id": t["facility_internal_id"],
                "loanx_id": loanx,
                "cusip": cusip,
                "issuer_name": t["borrower_canonical"],
                "facility_type": t["facility_type"],
                "counterparty_name": cpty_name,
                "counterparty_id": random_id("CPTY", 5),
                "counterparty_lei": t["buyer_lei"],
                "buy_sell": "Sell",
                "par_amount": t["par_amount"],
                "trade_price": price,
                "all_in_rate": f"SOFR + {spread_bps}bps",
                "trade_date": t["trade_date"].strftime("%Y-%m-%d"),
                "settlement_date": t["settlement_date"].strftime("%Y-%m-%d"),
                "trade_status": "Pending",
                "currency": t["currency"],
                "settlement_type": "Assignment",
                "booking_timestamp": t["trader_booking_ts"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                "last_modified": t["trader_booking_ts"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                "comments": "",
            })

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def write_sales_book(trades: list[dict], path: Path):
    """Write sales_book.csv."""
    fieldnames = [
        "allocation_id", "parent_trade_id", "sales_person_id",
        "client_name", "client_account", "client_id",
        "facility_internal_id", "issuer_name", "buy_sell",
        "allocated_amount", "trade_price", "gross_amount", "commission",
        "net_amount", "fee_type",
        "trade_date", "settlement_date", "allocation_status",
        "block_trade_flag", "block_total_amount", "booking_timestamp",
    ]

    rows = []
    for t in trades:
        # Skip trades with missing_submission = sales
        if t.get("_missing") == "sales":
            continue

        # Apply break distortions
        client_name = t.get("_sales_client_name", t["buyer_legal_name"])
        alloc_amount = t.get("_sales_amount", t["par_amount"])
        settle_date = t.get("_sales_settle_date", t["settlement_date"])

        if t["is_block"]:
            # Split across multiple allocations
            remaining = alloc_amount
            for a in range(t["num_allocations"]):
                alloc_id = random_id("ALLOC-2026")
                if a == t["num_allocations"] - 1:
                    this_amount = remaining
                else:
                    this_amount = round(alloc_amount / t["num_allocations"], 2)
                    remaining -= this_amount

                acct_suffix = random.choice(["CLO 2025-1", "CLO 2025-2", "Credit Fund I", "Credit Fund II", "Loan Fund A"])
                gross = round(this_amount * (t["trade_price"] / 100), 2)
                comm = round(t["commission"] / t["num_allocations"], 2)

                rows.append({
                    "allocation_id": alloc_id,
                    "parent_trade_id": t["trade_id"],
                    "sales_person_id": t["sales_person_id"],
                    "client_name": client_name,
                    "client_account": f"{client_name.split()[0]} {acct_suffix}",
                    "client_id": random_id("CLT", 5),
                    "facility_internal_id": t["facility_internal_id"],
                    "issuer_name": t.get("borrower_variants", [t["borrower_canonical"]])[random.randint(0, 1)],
                    "buy_sell": "Buy",
                    "allocated_amount": this_amount,
                    "trade_price": t["trade_price"],
                    "gross_amount": gross,
                    "commission": comm,
                    "net_amount": round(gross + comm, 2),
                    "fee_type": random.choice(["Markup on price", "Flat fee", "Spread"]),
                    "trade_date": t["trade_date"].strftime("%Y-%m-%d"),
                    "settlement_date": settle_date.strftime("%Y-%m-%d") if isinstance(settle_date, datetime) else settle_date,
                    "allocation_status": "Allocated",
                    "block_trade_flag": "Y",
                    "block_total_amount": t["par_amount"],
                    "booking_timestamp": t["sales_booking_ts"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                })
        else:
            gross = round(alloc_amount * (t["trade_price"] / 100), 2)
            rows.append({
                "allocation_id": random_id("ALLOC-2026"),
                "parent_trade_id": t["trade_id"],
                "sales_person_id": t["sales_person_id"],
                "client_name": client_name,
                "client_account": f"{client_name.split()[0]} Main Account",
                "client_id": random_id("CLT", 5),
                "facility_internal_id": t["facility_internal_id"],
                "issuer_name": t.get("borrower_variants", [t["borrower_canonical"]])[random.randint(0, 1)],
                "buy_sell": "Buy",
                "allocated_amount": alloc_amount,
                "trade_price": t["trade_price"],
                "gross_amount": gross,
                "commission": t["commission"],
                "net_amount": round(gross + t["commission"], 2),
                "fee_type": random.choice(["Markup on price", "Flat fee", "Spread"]),
                "trade_date": t["trade_date"].strftime("%Y-%m-%d"),
                "settlement_date": settle_date.strftime("%Y-%m-%d") if isinstance(settle_date, datetime) else settle_date,
                "allocation_status": "Allocated",
                "block_trade_flag": "N",
                "block_total_amount": "",
                "booking_timestamp": t["sales_booking_ts"].strftime("%Y-%m-%dT%H:%M:%SZ"),
            })

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def write_clearpar_records(trades: list[dict], path: Path):
    """Write clearpar_records.csv."""
    fieldnames = [
        "clearpar_trade_id", "loanx_id", "cusip", "facility_name",
        "borrower_name",
        "buyer_legal_name", "buyer_lei", "buyer_meid",
        "seller_legal_name", "seller_lei", "seller_meid",
        "agent_bank", "trade_type", "buy_sell",
        "par_amount", "trade_price", "accrued_interest", "settlement_amount",
        "delay_comp_flag", "currency",
        "trade_date", "expected_settlement_date", "actual_settlement_date",
        "assignment_effective_date",
        "match_status", "break_fields", "submission_timestamp", "counterparty_submitted",
    ]

    rows = []
    for t in trades:
        # Skip trades with missing_submission = clearpar
        if t.get("_missing") == "clearpar":
            continue

        # Apply break distortions
        buyer_name = t.get("_cp_buyer_name", t["buyer_legal_name"])
        loanx = t.get("_cp_loanx_id", t["loanx_id"]) if "_cp_loanx_id" in t else t["loanx_id"]
        cusip = t.get("_cp_cusip", t["cusip"]) if "_cp_cusip" in t else t["cusip"]
        price = t.get("_cp_price", t["trade_price"])
        amount = t.get("_cp_amount", t["par_amount"])
        trade_date = t.get("_cp_trade_date", t["trade_date"])
        settle_date = t.get("_cp_settle_date", t["settlement_date"])

        # Determine match status and break fields
        if t["has_break"] and t["break_type"] != "missing_submission":
            match_status = "Unmatched"
            break_fields = t.get("_break_detail", t["break_type"])
        else:
            match_status = "Matched"
            break_fields = ""

        rows.append({
            "clearpar_trade_id": t["clearpar_trade_id"],
            "loanx_id": loanx,
            "cusip": cusip,
            "facility_name": t["facility_name"],
            "borrower_name": t["borrower_canonical"],
            "buyer_legal_name": buyer_name,
            "buyer_lei": t["buyer_lei"],
            "buyer_meid": random_id("ME", 5),
            "seller_legal_name": t["seller_legal_name"],
            "seller_lei": t["seller_lei"],
            "seller_meid": random_id("ME", 5),
            "agent_bank": t["agent_bank"],
            "trade_type": "Par",
            "buy_sell": "Buy",
            "par_amount": amount,
            "trade_price": price,
            "accrued_interest": t["accrued_interest"],
            "settlement_amount": t["settlement_amount"],
            "delay_comp_flag": random.choice(["Y", "N"]),
            "currency": t["currency"],
            "trade_date": trade_date.strftime("%Y-%m-%d") if isinstance(trade_date, datetime) else str(trade_date),
            "expected_settlement_date": settle_date.strftime("%Y-%m-%d") if isinstance(settle_date, datetime) else str(settle_date),
            "actual_settlement_date": "",
            "assignment_effective_date": settle_date.strftime("%Y-%m-%d") if isinstance(settle_date, datetime) else str(settle_date),
            "match_status": match_status,
            "break_fields": break_fields,
            "submission_timestamp": t["cp_submission_ts"].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "counterparty_submitted": "Y",
        })

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def write_resolved_breaks(trades: list[dict], path: Path):
    """Write resolved_breaks.csv — the ground truth for evaluation."""
    fieldnames = [
        "break_id", "clearpar_trade_id", "trade_id", "allocation_id",
        "break_type", "break_category", "break_fields",
        "trader_value", "sales_value", "clearpar_value",
        "resolution_action", "resolved_value", "resolution_notes",
        "resolved_by", "resolved_timestamp", "resolution_time_hours",
    ]

    rows = []
    resolvers = ["ops_analyst_1", "ops_analyst_2", "ops_analyst_3", "senior_ops", "trade_support"]

    for t in trades:
        if not t["has_break"]:
            continue

        break_detail = t.get("_break_detail", "")
        resolution = t.get("_resolution", "")

        # Determine field-level values for the break
        trader_val = ""
        sales_val = ""
        cp_val = ""

        bt = t["break_type"]
        if bt == "counterparty_name":
            trader_val = t.get("_trader_cpty_name", t["buyer_short_name"])
            sales_val = t.get("_sales_client_name", t["buyer_legal_name"])
            cp_val = t.get("_cp_buyer_name", t["buyer_legal_name"])
        elif bt == "amount_mismatch":
            trader_val = str(t["par_amount"])
            sales_val = str(t.get("_sales_amount", t["par_amount"]))
            cp_val = str(t.get("_cp_amount", t["par_amount"]))
        elif bt == "facility_id":
            trader_val = t.get("_trader_loanx", t["loanx_id"])
            sales_val = t["facility_internal_id"]
            cp_val = t.get("_cp_loanx_id", t["loanx_id"])
        elif bt == "price_mismatch":
            trader_val = str(t.get("_trader_price", t["trade_price"]))
            sales_val = str(t["trade_price"])
            cp_val = str(t.get("_cp_price", t["trade_price"]))
        elif bt == "date_mismatch":
            trader_val = t["trade_date"].strftime("%Y-%m-%d")
            sales_val = str(t.get("_sales_settle_date", t["settlement_date"]).strftime("%Y-%m-%d") if isinstance(t.get("_sales_settle_date", t["settlement_date"]), datetime) else "")
            cp_val = str(t.get("_cp_trade_date", t.get("_cp_settle_date", t["trade_date"])))
            if isinstance(cp_val, str) and "datetime" not in cp_val:
                pass
            else:
                cp_val = cp_val.strftime("%Y-%m-%d") if hasattr(cp_val, 'strftime') else str(cp_val)
        elif bt == "legal_entity":
            trader_val = t.get("_trader_seller", "")
            sales_val = t["seller_legal_name"]
            cp_val = t["seller_legal_name"]
        elif bt == "missing_submission":
            missing = t.get("_missing", "")
            trader_val = "MISSING" if missing == "trader" else t["trade_id"]
            sales_val = "MISSING" if missing == "sales" else "present"
            cp_val = "MISSING" if missing == "clearpar" else t["clearpar_trade_id"]
        elif bt == "duplicate":
            trader_val = f"{t['trade_id']},{t.get('_duplicate_trade_id', '')}"
            sales_val = t["trade_id"]
            cp_val = t["clearpar_trade_id"]

        # Resolution action
        action_map = {
            "counterparty_name": "update_name",
            "amount_mismatch": "correct_amount",
            "facility_id": "map_facility_id",
            "missing_submission": "submit_missing",
            "price_mismatch": "correct_price",
            "date_mismatch": "correct_date",
            "legal_entity": "rebook_entity",
            "duplicate": "cancel_duplicate",
        }

        resolve_time = random.uniform(0.5, 48.0)
        resolve_ts = t["trader_booking_ts"] + timedelta(hours=resolve_time)

        # Format cp_val for dates
        if isinstance(cp_val, datetime):
            cp_val = cp_val.strftime("%Y-%m-%d")

        rows.append({
            "break_id": random_id("BRK-2026"),
            "clearpar_trade_id": t["clearpar_trade_id"],
            "trade_id": t["trade_id"],
            "allocation_id": "",
            "break_type": bt,
            "break_category": bt.split("_")[0],
            "break_fields": break_detail,
            "trader_value": trader_val,
            "sales_value": sales_val,
            "clearpar_value": cp_val,
            "resolution_action": action_map.get(bt, "manual_review"),
            "resolved_value": resolution,
            "resolution_notes": break_detail,
            "resolved_by": random.choice(resolvers),
            "resolved_timestamp": resolve_ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "resolution_time_hours": round(resolve_time, 1),
        })

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


# ---------------------------------------------------------------------------
# Reference Data (for matcher/remediator to use)
# ---------------------------------------------------------------------------

def write_reference_data(path: Path):
    """Write entity_map.csv — LEI to legal name mapping for the matcher."""
    fieldnames = ["legal_name", "short_name", "system_name", "lei"]

    rows = []
    for entity in BUYER_ENTITIES + SELLER_ENTITIES:
        rows.append({
            "legal_name": entity[0],
            "short_name": entity[1],
            "system_name": entity[2],
            "lei": entity[3],
        })

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def write_facility_map(trades: list[dict], path: Path):
    """Write facility_map.csv — internal ID to LoanX/CUSIP mapping."""
    fieldnames = ["facility_internal_id", "loanx_id", "cusip", "issuer_name", "facility_type", "facility_name"]

    seen = set()
    rows = []
    for t in trades:
        fid = t["facility_internal_id"]
        if fid not in seen:
            seen.add(fid)
            rows.append({
                "facility_internal_id": fid,
                "loanx_id": t["loanx_id"],
                "cusip": t["cusip"],
                "issuer_name": t["borrower_canonical"],
                "facility_type": t["facility_type"],
                "facility_name": t["facility_name"],
            })

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Generate synthetic loan trade reconciliation data")
    parser.add_argument("--num-trades", type=int, default=200, help="Number of base trades to generate")
    parser.add_argument("--break-rate", type=float, default=0.35, help="Fraction of trades with breaks (0-1)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Generating {args.num_trades} trades (break rate: {args.break_rate:.0%}, seed: {args.seed})...")

    # Step 1: Generate clean base trades
    trades = generate_base_trades(args.num_trades, args.seed)
    print(f"  Generated {len(trades)} base trades")

    # Step 2: Inject breaks
    trades = inject_breaks(trades, args.break_rate)
    num_breaks = sum(1 for t in trades if t["has_break"])
    print(f"  Injected {num_breaks} breaks across {len(BREAK_TYPES)} break types")

    # Step 3: Apply break-specific distortions
    for t in trades:
        if t["has_break"] and t["break_type"] in BREAK_APPLIERS:
            BREAK_APPLIERS[t["break_type"]](t)

    # Step 4: Write CSVs
    n_trader = write_trader_book(trades, DATA_DIR / "trader_book.csv")
    n_sales = write_sales_book(trades, DATA_DIR / "sales_book.csv")
    n_cp = write_clearpar_records(trades, DATA_DIR / "clearpar_records.csv")
    n_breaks = write_resolved_breaks(trades, DATA_DIR / "resolved_breaks.csv")
    n_entities = write_reference_data(DATA_DIR / "entity_map.csv")
    n_facilities = write_facility_map(trades, DATA_DIR / "facility_map.csv")

    print(f"\nData written to {DATA_DIR}/:")
    print(f"  trader_book.csv        — {n_trader} rows")
    print(f"  sales_book.csv         — {n_sales} rows")
    print(f"  clearpar_records.csv   — {n_cp} rows")
    print(f"  resolved_breaks.csv    — {n_breaks} rows (ground truth)")
    print(f"  entity_map.csv         — {n_entities} rows (reference)")
    print(f"  facility_map.csv       — {n_facilities} rows (reference)")

    # Print break distribution
    from collections import Counter
    break_dist = Counter(t["break_type"] for t in trades if t["has_break"])
    print(f"\nBreak distribution:")
    for bt, count in break_dist.most_common():
        print(f"  {bt:25s} — {count:3d} ({count/num_breaks:.0%})")


if __name__ == "__main__":
    main()
