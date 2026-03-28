 This is a great problem to apply this pattern to. Let me first make sure I understand the domain correctly (and help you build your mental model), then map the
  auto-research pattern onto it.

  The Syndicated Loan Trade Lifecycle

  (I believe you're referring to ClearPar by S&P Global Market Intelligence — the standard platform for loan trade matching/settlement.)

  Here's the flow, simplified:

   TRADE INITIATION                 BOOKING                    MATCHING & SETTLEMENT
   ─────────────────          ─────────────────────        ──────────────────────────

   Trader ←→ Sales            Trader books in              Both sides submit to
   "Loan X available           Trading/Risk System          ClearPar (S&P)
    at 99.5, $10M par"        (position, price,               ↓
         ↓                     counterparty, facility)     ClearPar attempts
   Sales → Clients                                         to match:
   "Anyone interested?"        Sales books in               - Facility ID
         ↓                     Sales/CRM System             - Par amount
   Client says yes             (client allocation,          - Price
         ↓                      fees, commission)           - Trade/settle date
   Trade agreed                                             - Counterparty
                               ↓ If block trade ↓              ↓
                               Allocations split          MATCH ✓ → Settlement
                               across client accounts        (agent bank processes
                                                              assignment, T+7)
                                                         BREAK ✗ → Manual fix queue

  The Three Books That Must Agree

  ┌─────────────────┬─────────────────────────┬───────────────────────────────────────┬─────────────────────────────────────────────────────────────┐
  │      Book       │         System          │              Who Owns It              │                      What It Captures                       │
  ├─────────────────┼─────────────────────────┼───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
  │ Trader Book     │ Trading/Risk system     │ Trader                                │ Position, price, counterparty, facility, risk               │
  ├─────────────────┼─────────────────────────┼───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
  │ Sales Book      │ Sales/allocation system │ Sales                                 │ Client, allocation amounts, fees, commission splits         │
  ├─────────────────┼─────────────────────────┼───────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
  │ ClearPar Record │ S&P ClearPar            │ External (both counterparties submit) │ Standardized trade details from both buy-side and sell-side │
  └─────────────────┴─────────────────────────┴───────────────────────────────────────┴─────────────────────────────────────────────────────────────┘

  The reconciliation problem: These three sources should tell the same story about every trade. They almost never do on the first pass.

  ---
  Why Matches Fail (The Break Taxonomy)

  This is critical to understand before applying automation. Breaks fall into patterns:

  Identity Breaks — "Who/What"

  - Counterparty name mismatch: Your system says "GS Capital Partners" → ClearPar has "Goldman Sachs Asset Mgmt LLC"
  - Facility ID mismatch: Internal ID vs LoanX ID vs CUSIP vs ISIN — different systems use different identifiers for the same loan
  - Legal entity confusion: Trader booked under Entity A, but the trade should be under Entity B (different legal entities within the same firm)

  Economic Breaks — "How Much"

  - Amount discrepancy: Trader booked $10M, sales allocated $9.5M + $0.5M across two accounts but one allocation didn't flow through
  - Price mismatch: 99.50 vs 99.500 vs clean price vs dirty price (accrued interest handling)
  - Fee netting: Sales booked gross amount, trader booked net-of-fees amount — off by exactly the commission

  Temporal Breaks — "When"

  - Trade date vs settlement date confusion: One system captured trade date, another captured expected settlement date
  - Stale bookings: Trade was amended (price changed from 99.5 to 99.25) but one system wasn't updated
  - Timezone: Trade agreed at 5:30pm NY, one system logged it as today, another as tomorrow

  Structural Breaks — "Missing Pieces"

  - One-sided booking: Trader booked it, sales hasn't allocated yet
  - Partial allocation: Block trade for $50M, only $35M allocated to clients, $15M sitting unallocated
  - Duplicate bookings: Same trade entered twice in one system (often after a failed amendment)

  ---
  How the Auto-Research Pattern Applies

  Here's the key insight: matching and remediation rules are code, and match rate is a score. That makes this a perfect fit for the autonomous loop.

  Phase 1: Matching Rule Optimization

  program.md says:
  ─────────────────
  You have:
  - matcher.py: contains matching rules (fuzzy name matching, amount tolerance,
    date windowing, composite key logic)
  - evaluate.py: runs matcher against historical_breaks.csv (1000 known breaks
    with manually resolved ground truth), outputs match_rate and false_positive_rate
  - The data has three sources per trade: trader_book, sales_book, clearpar_record

  Loop:
  1. Modify matching rules in matcher.py
  2. Run: python evaluate.py > results.log
  3. Metric: match_rate (what % of known breaks would auto-resolve correctly)
  4. Constraint: false_positive_rate < 0.1% (wrong matches are very expensive)
  5. Keep if match_rate improves without violating constraint

  What the agent discovers over 100 iterations:
  - "When counterparty names differ but LEI codes match → same entity, match them"
  - "When amounts differ by exactly 0.25% of par → it's the commission, net it out and re-match"
  - "When trade dates differ by 1 day and one timestamp is after 5pm ET → timezone issue, treat as same day"
  - "When facility has no CUSIP but issuer name fuzzy-matches at >92% and maturity date matches → same facility"

  Phase 2: Break Pattern Detection

  program.md says:
  ─────────────────
  You have:
  - analyzer.py: clusters historical breaks by root cause, outputs pattern
    descriptions and their frequency
  - historical_breaks.csv: 10,000 past breaks with resolution notes

  Loop:
  1. Modify clustering/classification logic in analyzer.py
  2. Run analysis
  3. Metric: silhouette_score (cluster quality) + coverage (% of breaks explained)
  4. Keep if pattern detection improves

  What the agent discovers:
  - "73% of breaks with Counterparty X fail because their system truncates facility names at 30 characters"
  - "All breaks on trades booked after 4pm on Fridays are missing settlement dates — likely a batch job timing issue"
  - "Allocation breaks cluster around month-end — sales team is rushing to book before close"

  Phase 3: Auto-Remediation Rule Discovery

  This is the most powerful application:

  program.md says:
  ─────────────────
  You have:
  - remediator.py: contains remediation rules — when a break is detected,
    these rules attempt to auto-fix (suggest the correct value)
  - evaluate.py: runs remediator against historical breaks where we know the
    manual fix that was applied, outputs:
    - auto_fix_rate: % of breaks that can be auto-resolved
    - accuracy: % of auto-fixes that match the human resolution
  - Constraint: accuracy must be > 99% (bad auto-fixes create downstream problems)

  Loop:
  1. Modify remediation rules in remediator.py
  2. Run evaluation
  3. Keep if auto_fix_rate improves while accuracy stays > 99%

  What the agent builds over time:
  # Example rules the agent might discover and codify:

  def fix_amount_break(trader_amt, sales_amt, fee_schedule):
      """If diff equals expected commission, the sales booking is gross."""
      expected_fee = trader_amt * fee_schedule.rate
      if abs(trader_amt - sales_amt) - expected_fee < 0.01:
          return sales_amt - expected_fee  # net it

  def fix_counterparty_break(trader_cpty, clearpar_cpty, lei_map):
      """Normalize via LEI lookup."""
      if lei_map.get(trader_cpty) == lei_map.get(clearpar_cpty):
          return clearpar_cpty  # use ClearPar's canonical name

  def fix_missing_allocation(trade, sales_book):
      """Flag one-sided trades older than T+1 for sales follow-up."""
      if trade.age_days > 1 and trade.id not in sales_book:
          return Action.ESCALATE_TO_SALES, f"Trade {trade.id} unallocated for {trade.age_days} days"

  ---
  Concrete Architecture I'd Suggest

  auto-recon/
  ├── prepare.py          # Load and normalize data from all 3 sources
  │                       # (trader book, sales book, ClearPar)
  │                       # Define the evaluation harness
  │
  ├── matcher.py          # ← Agent modifies this
  │                       # Matching rules, fuzzy logic, tolerance thresholds,
  │                       # composite key definitions, normalization functions
  │
  ├── remediator.py       # ← Agent modifies this
  │                       # Auto-fix rules for known break patterns
  │
  ├── evaluate.py         # Runs matcher + remediator against historical breaks
  │                       # Outputs: match_rate, false_positive_rate, auto_fix_rate
  │
  ├── program.md          # Agent instructions (the "research protocol")
  │
  └── data/
      ├── trader_book.csv
      ├── sales_book.csv
      ├── clearpar_records.csv
      └── resolved_breaks.csv    # Ground truth: past breaks + human resolutions

  The beauty is that every improvement the agent makes is a git commit with a description — so your operations team can review why a new rule was added and approve
   it before it goes to production. It's not a black box.

  ---
  Where to Start

  Given that you're new to the space, I'd suggest:

  1. First: Get a sample dataset of historical breaks with their manual resolutions — this is your ground truth and evaluation set
  2. Second: Build prepare.py — normalize the three data sources into a common schema
  3. Third: Write a simple baseline matcher.py (exact match on key fields)
  4. Fourth: Write evaluate.py that scores match rate against ground truth
  5. Fifth: Write program.md and let the agent loose

  Want me to start building this out as a working prototype in this repo? I'd need to know a bit more about the data format — what fields you typically see in the
  trader book, sales book, and ClearPar records.
