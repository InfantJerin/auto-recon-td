Based on my domain knowledge, here are the typical data formats across these systems. ClearPar's exact schema isn't publicly documented in detail, but the
    fields are well-known in the industry from LSTA standards and common practice.

    ---
    1. ClearPar Record (S&P Global — Trade Matching Platform)

    ClearPar is where both counterparties submit their side of the trade for matching. The key fields:

    Trade Identification

    ┌───────────────────────┬─────────────────────────────────────────────┬─────────────────┐
    │         Field         │                 Description                 │     Example     │
    ├───────────────────────┼─────────────────────────────────────────────┼─────────────────┤
    │ clearpar_trade_id     │ ClearPar's unique trade reference           │ CP-2026-0384721 │
    ├───────────────────────┼─────────────────────────────────────────────┼─────────────────┤
    │ loanx_id (LIN)        │ LoanX Identifier — S&P's unique facility ID │ LX123456        │
    ├───────────────────────┼─────────────────────────────────────────────┼─────────────────┤
    │ cusip                 │ CUSIP identifier (if available)             │ 12345ABC6       │
    ├───────────────────────┼─────────────────────────────────────────────┼─────────────────┤
    │ isin                  │ ISIN (less common for loans)                │ US12345ABC67    │
    ├───────────────────────┼─────────────────────────────────────────────┼─────────────────┤
    │ facility_name         │ Name of the loan facility                   │ Acme Corp TL-B  │
    ├───────────────────────┼─────────────────────────────────────────────┼─────────────────┤
    │ credit_agreement_date │ Date of the underlying credit agreement     │ 2025-06-15      │
    └───────────────────────┴─────────────────────────────────────────────┴─────────────────┘

    Counterparty Information

    ┌───────────────────┬────────────────────────────────────────┬────────────────────────────────────┐
    │       Field       │              Description               │              Example               │
    ├───────────────────┼────────────────────────────────────────┼────────────────────────────────────┤
    │ buyer_legal_name  │ Legal entity name of buyer             │ BlueStar Capital Mgmt LLC          │
    ├───────────────────┼────────────────────────────────────────┼────────────────────────────────────┤
    │ buyer_lei         │ Legal Entity Identifier (LEI) of buyer │ 5493001KJTIIGC8Y1R12               │
    ├───────────────────┼────────────────────────────────────────┼────────────────────────────────────┤
    │ buyer_meid        │ Markit Entity ID                       │ ME-00456                           │
    ├───────────────────┼────────────────────────────────────────┼────────────────────────────────────┤
    │ seller_legal_name │ Legal entity name of seller            │ Goldman Sachs Lending Partners LLC │
    ├───────────────────┼────────────────────────────────────────┼────────────────────────────────────┤
    │ seller_lei        │ LEI of seller                          │ 784500A4KRMB29H5GX07               │
    ├───────────────────┼────────────────────────────────────────┼────────────────────────────────────┤
    │ seller_meid       │ Markit Entity ID                       │ ME-00123                           │
    ├───────────────────┼────────────────────────────────────────┼────────────────────────────────────┤
    │ agent_bank        │ Administrative agent for the loan      │ JPMorgan Chase Bank NA             │
    └───────────────────┴────────────────────────────────────────┴────────────────────────────────────┘

    Trade Economics

    ┌───────────────────┬────────────────────────────────────────┬───────────────┐
    │       Field       │              Description               │    Example    │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ trade_type        │ Par / Distressed / Direct Lending      │ Par           │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ buy_sell          │ Direction from submitter's perspective │ Buy           │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ par_amount        │ Face/par amount being traded           │ 10,000,000.00 │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ trade_price       │ Price as % of par                      │ 99.500        │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ settlement_amount │ Calculated: par × price + accrued      │ 9,975,342.47  │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ accrued_interest  │ Interest accrued to settlement date    │ 25,342.47     │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ delay_comp_flag   │ Whether delayed compensation applies   │ Y             │
    ├───────────────────┼────────────────────────────────────────┼───────────────┤
    │ currency          │ Trade currency                         │ USD           │
    └───────────────────┴────────────────────────────────────────┴───────────────┘

    Dates

    ┌───────────────────────────┬───────────────────────────────────────┬────────────────┐
    │           Field           │              Description              │    Example     │
    ├───────────────────────────┼───────────────────────────────────────┼────────────────┤
    │ trade_date                │ Date trade was agreed                 │ 2026-03-15     │
    ├───────────────────────────┼───────────────────────────────────────┼────────────────┤
    │ expected_settlement_date  │ Target settlement (typically T+7 par) │ 2026-03-22     │
    ├───────────────────────────┼───────────────────────────────────────┼────────────────┤
    │ actual_settlement_date    │ When it actually settled              │ null (pending) │
    ├───────────────────────────┼───────────────────────────────────────┼────────────────┤
    │ assignment_effective_date │ When assignment takes legal effect    │ 2026-03-22     │
    └───────────────────────────┴───────────────────────────────────────┴────────────────┘

    Status / Matching

    ┌────────────────────────┬─────────────────────────────────────────┬────────────────────────────────┐
    │         Field          │               Description               │            Example             │
    ├────────────────────────┼─────────────────────────────────────────┼────────────────────────────────┤
    │ match_status           │ Matched / Unmatched / Partial / Alleged │ Unmatched                      │
    ├────────────────────────┼─────────────────────────────────────────┼────────────────────────────────┤
    │ break_fields           │ Which fields don't match                │ [par_amount, buyer_legal_name] │
    ├────────────────────────┼─────────────────────────────────────────┼────────────────────────────────┤
    │ submission_timestamp   │ When this side submitted                │ 2026-03-15T14:32:00Z           │
    ├────────────────────────┼─────────────────────────────────────────┼────────────────────────────────┤
    │ counterparty_submitted │ Has the other side submitted?           │ Y                              │
    └────────────────────────┴─────────────────────────────────────────┴────────────────────────────────┘

    ---
    2. Trader Book (Internal Trading/Risk System)

    This is what the trader sees in systems like Murex, Calypso, Summit, or internal proprietary systems:

    ┌──────────────────────┬───────────────────────────────────────────┬─────────────────────────────┐
    │        Field         │                Description                │           Example           │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ trade_id             │ Internal trade reference                  │ LN-2026-039482              │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ trader_id            │ Who booked the trade                      │ JSMITH                      │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ desk                 │ Trading desk                              │ US_LOAN_TRADING             │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ book                 │ Trading book/portfolio                    │ FLOW_LOANS_1                │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ strategy             │ Trading strategy tag                      │ SECONDARY_FLOW              │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ facility_internal_id │ Internal facility identifier              │ FAC-889201                  │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ loanx_id             │ LoanX ID (if mapped)                      │ LX123456                    │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ cusip                │ CUSIP (if available)                      │ 12345ABC6                   │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ issuer_name          │ Borrower/issuer name                      │ Acme Corporation            │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ facility_type        │ Term Loan A/B, Revolver, etc.             │ Term Loan B                 │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ counterparty_name    │ Who you're trading with                   │ BlueStar Capital            │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ counterparty_id      │ Internal counterparty ID                  │ CPTY-00456                  │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ counterparty_lei     │ LEI (if enriched)                         │ 5493001KJTIIGC8Y1R12        │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ buy_sell             │ Direction                                 │ Sell                        │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ par_amount           │ Face amount                               │ 10,000,000.00               │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ trade_price          │ Price (% of par)                          │ 99.500                      │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ all_in_rate          │ Interest rate (SOFR + spread)             │ SOFR + 325bps               │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ trade_date           │ When trade was agreed                     │ 2026-03-15                  │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ settlement_date      │ Expected settlement                       │ 2026-03-22                  │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ trade_status         │ Pending / Confirmed / Settled / Cancelled │ Pending                     │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ currency             │ Currency                                  │ USD                         │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ settlement_type      │ Assignment / Participation                │ Assignment                  │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ booking_timestamp    │ When trader booked it                     │ 2026-03-15T14:15:00Z        │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ last_modified        │ Last update timestamp                     │ 2026-03-15T14:15:00Z        │
    ├──────────────────────┼───────────────────────────────────────────┼─────────────────────────────┤
    │ comments             │ Free text notes                           │ "client wants quick settle" │
    └──────────────────────┴───────────────────────────────────────────┴─────────────────────────────┘

    ---
    3. Sales Book (Sales/Allocation System)

    What the salesperson and middle office track:

    ┌──────────────────────┬──────────────────────────────────────────────────────┬───────────────────────────┐
    │        Field         │                     Description                      │          Example          │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ allocation_id        │ Unique allocation reference                          │ ALLOC-2026-08831          │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ parent_trade_id      │ Link to block/parent trade (if allocated from block) │ LN-2026-039480            │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ sales_person_id      │ Salesperson who originated                           │ MJONES                    │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ client_name          │ Client/investor name                                 │ BlueStar Capital Mgmt LLC │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ client_account       │ Specific account/fund                                │ BlueStar CLO 2025-1       │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ client_id            │ Internal client ID                                   │ CLT-00456                 │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ facility_internal_id │ Internal facility ID                                 │ FAC-889201                │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ issuer_name          │ Borrower name                                        │ Acme Corp                 │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ buy_sell             │ Direction from client's perspective                  │ Buy                       │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ allocated_amount     │ Par amount allocated to this client                  │ 10,000,000.00             │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ trade_price          │ Price                                                │ 99.500                    │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ gross_amount         │ Before fees                                          │ 9,950,000.00              │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ commission           │ Sales commission/markup                              │ 25,000.00                 │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ net_amount           │ After fees                                           │ 9,975,000.00              │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ fee_type             │ How fee is structured                                │ Markup on price           │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ trade_date           │ Trade date                                           │ 2026-03-15                │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ settlement_date      │ Expected settlement                                  │ 2026-03-22                │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ allocation_status    │ Allocated / Pending / Confirmed                      │ Allocated                 │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ booking_timestamp    │ When sales booked                                    │ 2026-03-15T15:45:00Z      │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ block_trade_flag     │ Part of a larger block?                              │ Y                         │
    ├──────────────────────┼──────────────────────────────────────────────────────┼───────────────────────────┤
    │ block_total_amount   │ Total block amount                                   │ 50,000,000.00             │
    └──────────────────────┴──────────────────────────────────────────────────────┴───────────────────────────┘

    ---
    4. Common Break Patterns Mapped to Fields

    Now here's where it gets actionable — the typical breaks mapped to specific field mismatches:

    ┌───────────────────┬──────────────────────────────────────────────────────────────────────┬───────────────────────────────────────────────┬───────────────┐
    │    Break Type     │                           Fields Involved                            │                  Root Cause                   │   Frequency   │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Counterparty name │ buyer_legal_name vs counterparty_name vs client_name                 │ Different naming conventions across systems   │ ~30% of       │
    │                   │                                                                      │                                               │ breaks        │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Amount mismatch   │ par_amount (trader) vs allocated_amount (sales) vs par_amount        │ Partial allocations, fee netting, rounding    │ ~25%          │
    │                   │ (ClearPar)                                                           │                                               │               │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Facility ID       │ facility_internal_id vs loanx_id vs cusip                            │ No universal identifier, manual mapping       │ ~15%          │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Missing           │ One side in ClearPar, nothing on other                               │ Booking delay, forgot to submit               │ ~10%          │
    │ submission        │                                                                      │                                               │               │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Price mismatch    │ trade_price across systems                                           │ Clean vs dirty, rounding, amended price       │ ~8%           │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Date mismatch     │ trade_date / settlement_date                                         │ Timezone, T vs T+1, amended dates             │ ~5%           │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Legal entity      │ buyer_lei / seller_lei                                               │ Booked under wrong entity                     │ ~4%           │
    ├───────────────────┼──────────────────────────────────────────────────────────────────────┼───────────────────────────────────────────────┼───────────────┤
    │ Duplicate         │ trade_id / clearpar_trade_id                                         │ Amendment created new record instead of       │ ~3%           │
    │                   │                                                                      │ updating                                      │               │
    └───────────────────┴──────────────────────────────────────────────────────────────────────┴───────────────────────────────────────────────┴───────────────┘

    ---
    Putting It Together: The Prototype Schema

    Here's what I'd suggest for synthetic test data to build the prototype:

    trader_book.csv
    trade_id, trader_id, desk, book, facility_internal_id, loanx_id, cusip, issuer_name, facility_type, counterparty_name, counterparty_id, buy_sell, par_amount,
    trade_price, trade_date, settlement_date, trade_status, currency, booking_timestamp

    sales_book.csv
    allocation_id, parent_trade_id, sales_person_id, client_name, client_account, client_id, facility_internal_id, issuer_name, buy_sell, allocated_amount,
    trade_price, gross_amount, commission, net_amount, trade_date, settlement_date, allocation_status, block_trade_flag, booking_timestamp

    clearpar_records.csv
    clearpar_trade_id, loanx_id, cusip, facility_name, buyer_legal_name, buyer_lei, seller_legal_name, seller_lei, agent_bank, trade_type, buy_sell, par_amount,
    trade_price, accrued_interest, settlement_amount, currency, trade_date, expected_settlement_date, match_status, submission_timestamp

    resolved_breaks.csv (ground truth for the agent to learn from)
    break_id, clearpar_trade_id, trade_id, allocation_id, break_type, break_fields, trader_value, sales_value, clearpar_value, resolution_action, resolved_value,
    resolution_notes, resolved_by, resolved_timestamp

    ---
    Want me to go ahead and build the full prototype? I would:
    1. Generate realistic synthetic data with intentional breaks across all the patterns above
    2. Build prepare.py, matcher.py, remediator.py, evaluate.py
    3. Write the program.md for the autonomous agent loop

    That way you can run it even without real production data and see the pattern in action.

  Press Space, Enter, or Escape to dismiss
