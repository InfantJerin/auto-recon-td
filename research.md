
  The Core Pattern (Abstracted)

  loop forever:
    1. Agent forms a hypothesis (a change to some parameter/strategy/structure)
    2. Agent encodes it in code/config
    3. System runs a deterministic evaluation → produces a score
    4. Keep if better, discard if worse
    5. Log everything

  That's it. There's nothing ML-specific about this. The ingredients are:

  - A modifiable file (the "experiment space")
  - An evaluation function (produces a number)
  - A keep/discard rule

  You can apply this to any problem where you can score an outcome programmatically. Here are concrete financial use cases:

  ---
  1. Deal Term Optimization (ROE/IRR Maximization)

  The setup:
  - deal_model.py — a financial model that computes ROE, IRR, NPV, DSCR for a deal given a set of terms (interest rate, tenor, amortization schedule, covenants,
  equity contribution, fee structure)
  - program.md — "Modify deal terms in deal_model.py. Run the model. Maximize ROE while keeping DSCR > 1.25x and leverage < 4.0x. Keep if ROE improves without
  violating constraints."

  What the agent does overnight: Tests hundreds of term combinations — what if we extend tenor from 5y to 7y? What if we shift to interest-only for the first 2
  years? What if we add a prepayment penalty but lower the spread? Each is a "commit," evaluated, kept or discarded.

  This is essentially a smart parameter search over your deal model — but unlike a grid search, the agent reasons about which changes to try next.

  ---
  2. Opportunity Screening / Deal Sourcing

  The setup:
  - screener.py — pulls data from an API (or a local dataset of potential deals/investments), applies filters and scoring criteria, outputs a ranked list with a
  composite score
  - program.md — "Modify the screening criteria and scoring weights in screener.py. Run it. The evaluation metric is: how many of the top-20 results would have
  yielded >15% IRR historically (backtest). Keep if hit rate improves."

  What the agent does: Experiments with different screening logic — maybe adding a cash-flow-stability filter, or weighting revenue growth higher, or excluding
  certain sectors. Each iteration refines the screener.

  ---
  3. Risk Scenario Planning / Stress Testing

  The setup:
  - risk_model.py — takes a portfolio and a set of stress scenarios, computes losses, VaR, expected shortfall
  - scenarios.py — defines the stress scenarios (rate shocks, credit spread widening, FX moves, correlated defaults)
  - program.md — "Modify scenarios.py to find the most adversarial but plausible stress scenarios. The metric is: portfolio loss magnitude, subject to the
  constraint that each scenario must be within 3-sigma of historical observations. Maximize the loss found."

  What the agent does: Adversarial search for your portfolio's worst-case exposures. It's essentially red-teaming your book — finding the scenarios that hurt you
  most that you haven't thought of.

  ---
  4. Accounting / Book Optimization

  The setup:
  - allocation_model.py — models your entity structure, intercompany flows, depreciation schedules, cost allocations, transfer pricing
  - evaluate.py — computes effective tax rate, compliance score (are all allocations defensible?), and operational complexity score
  - program.md — "Modify allocation strategies in allocation_model.py. Minimize effective tax rate. Constraint: compliance score must be 100% (all allocations must   follow arm's-length principle). Secondary goal: minimize complexity."

  What the agent does: Explores different depreciation methods (straight-line vs. accelerated vs. bonus), cost allocation keys, entity routing — all while keeping
  the books clean and compliant.
  ---
  5. Loan / Credit Pricing

  The setup:
  - pricing_model.py — computes loan pricing given risk parameters (PD, LGD, EAD), funding cost, capital charges, operating costs, target return
  - evaluate.py — backtests against historical originations: would this pricing have won deals? Would it have been profitable? Outputs a combined score of win-rate
   × risk-adjusted-return
  - program.md — "Modify pricing parameters. Maximize risk-adjusted profitability while maintaining a competitive win rate above 30%."

  What the agent does: Finds the sweet spot between being competitive enough to win deals and being disciplined enough to make money.

  ---
  6. Reconciliation / Data Quality

  The setup:
  - reconcile.py — takes two ledgers (e.g., bank statement vs. GL, or trade confirmations vs. booking system), applies matching rules (exact match, fuzzy match,
  tolerance-based), outputs match rate and exceptions
  - program.md — "Modify matching rules in reconcile.py. Maximize match rate. Constraint: false positive rate must be < 0.1%. Keep if match rate improves."

  What the agent does: Experiments with different matching strategies — tolerance thresholds, date windows, fuzzy name matching algorithms, multi-field composite
  keys. Grinds through the long tail of unmatched items.

  ---
  7. Capital Structure / Funding Optimization

  The setup:
  - capital_model.py — models a firm's capital stack (equity, senior debt, mezzanine, revolver, etc.) with covenants, costs, and flexibility metrics
  - program.md — "Modify the capital structure. Minimize weighted average cost of capital (WACC). Constraints: maintain investment-grade ratios (Debt/EBITDA <
  3.5x, Interest Coverage > 3.0x, minimum liquidity of $50M). Keep if WACC improves."

  ---
  The General Template

  For any financial problem, you need to define three things:

  ┌───────────────────────────────────┬─────────────────────────────────────────────────────────────────────────────┐
  │             Component             │                             Question to Answer                              │
  ├───────────────────────────────────┼─────────────────────────────────────────────────────────────────────────────┤
  │ Experiment space (model.py)       │ What can the agent change? (terms, parameters, rules, allocations, weights) │
  ├───────────────────────────────────┼─────────────────────────────────────────────────────────────────────────────┤
  │ Evaluation function (evaluate.py) │ How do you score the result? (ROE, Sharpe, match rate, tax rate, loss)      │
  ├───────────────────────────────────┼─────────────────────────────────────────────────────────────────────────────┤
  │ Constraints (in program.md)       │ What must remain true? (compliance, covenants, regulatory limits)           │
  └───────────────────────────────────┴─────────────────────────────────────────────────────────────────────────────┘

  The power of this pattern over traditional optimization (like solver-based approaches) is that the agent reasons in natural language about what to try next. It
  doesn't just do grid search — it reads the results, forms theories ("the DSCR constraint is binding because of the amortization schedule, let me try a balloon
  structure"), and makes intelligent modifications. It's closer to how a human analyst would iterate, but it runs 12 experiments per hour without getting tired.

  ---
  Want me to build out a concrete prototype for one of these? For example, I could create a deal-term optimization version with deal_model.py, evaluate.py, and
  program.md that you could point an agent at.
