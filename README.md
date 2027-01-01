# SURECLAIM

**Warranty / insurance claim adjudication as a GenLayer Intelligent Contract (v3.12).**

Claim decisions are natural-language judgements over evidence: is this peril covered, does an exclusion apply, how much of the loss is actually proven? SureClaim splits the work three ways. Deterministic code verifies identity directly from the evidence document (below) and applies deductible, per-claim cap, reservation, pool solvency and payout. Consensus LLM judgement answers only the judgement questions — coverage/exclusions, evidence sufficiency, cost reasonableness — under a strict mandatory schema with no identity or unit fields for the model to assert. The model never sets the payout amount; claimed amount, deductible and cap are in the prompt so proven share is judged against the real money at stake.

## Structured evidence identity (v3.12)

The structured document has explicit boundaries and nothing financial outside them: identity block `SURECLAIM_BEGIN event_id <v> asset_id <v> serial_number <v> unit <U> repair_total <integer> SURECLAIM_END`, then a required itemised block `SURECLAIM_ITEMS_BEGIN item <label> <integer> [...] SURECLAIM_ITEMS_END` whose item amounts sum exactly to `repair_total`, then an optional metadata block `SURECLAIM_META_BEGIN invoice_id <INV-YYYY-NNN> issued_date <YYYY-MM-DD> SURECLAIM_META_END` with deterministic formats. Prose outside every block may only describe the loss: no digits in any script, no financial symbols, no currency code/word, no operator word and no cardinal number words (`Final amount 1000`, `8000-7000`, `8000 less 7000`, `8000ISK`, `8000 U.S.D.`, peso/dong-sign amounts are UNDETERMINED). Itemised amounts live in the items block; invoice numbers and dates live in the metadata block.

The evidence document must carry the structured blocks, e.g.:

```
SURECLAIM_BEGIN event_id evt-fall-001 asset_id laptop-sim-001 serial_number SIM-001 unit CREDITS repair_total 8000 SURECLAIM_END
SURECLAIM_ITEMS_BEGIN item panel 5200 item labour 1800 item diagnostics 600 item tax 400 SURECLAIM_ITEMS_END
SURECLAIM_META_BEGIN invoice_id INV-2027-801 issued_date 2027-01-01 SURECLAIM_META_END
```

Before any LLM call, the contract parses these five fields from the hash-locked document and exact-matches `event_id` / `asset_id` / `serial_number` / `unit` against the locked claim and policy unit; `repair_total` must be an integer. A single wrong value (wrong event, asset, serial — including substring traps like SN-c1 inside SN-c10 — or a USD document against a CREDITS policy) is a conclusive **DENIED** with zero payout, however the model would judge. Exactly one document in this format is accepted (v3.12): each field name must occur exactly once in the whole document — duplicate keys reject even when identical or malformed (a second `unit: "USD"` is a contradiction, never ignored) — fields contiguous in canonical order, exact types, maximal tokens with no partial reads (`repair_total 8000,00`, `8000/2`, `serial_number SN-c1/9` are not 800/8000/SN-c1), no string-to-number coercion, no alternate separators, canonical uppercase unit, plain integer `repair_total`, the identity block is closed by `SURECLAIM_END`, the itemised sum must equal `repair_total` exactly, metadata must match its deterministic formats with a real calendar date (leap years included; `2027-02-31` is inconclusive), repair-domain technical acronyms (OEM, CPU, LED, AC, IT, …) are allowed in prose, and prose outside every block carries no digits, financial symbols or cardinal number words — any conflicting amount or currency anywhere else, in any separator/punctuation/joined form — including a split currency declaration with no digit (`Invoice currency U.S.D.`, `in U. S. D.`, `in U S D`, rejoined before the prose check, every contiguous substring checked so a single letter before or after cannot hide the code (v3.12)) — is UNDETERMINED with zero payout. A missing, duplicate or malformed field is **UNDETERMINED**: not denied, no payout, appeal not consumed, reservation held. A document whose visible text exceeds the 4,000-char excerpt bound is likewise inconclusive instead of silently truncated, so a contradiction past the bound cannot be invisible. `proven_amount` is capped at `min(claimed_amount, verified repair_total)`, so an invoice for 6,000 can never prove 8,000.

## Lifecycle

1. `create_policy(policy_id, title, terms, exclusions, deductible, per_claim_cap, duration_secs, unit)` payable — funds the pool; terms/exclusions hash-locked and immutable; one locked `unit` for the whole policy, never converted.
2. `file_claim(policy_id, claim_id, claimed_amount, incident, evidence_url, pinned_quote, evidence_sha256, event_id, asset_id, serial_number, unit)` — event/asset/serial/original incident locked at filing (single-use per policy), unit must equal the policy unit — amount clamped to cap and **reserved inside the pool at filing**. Owner cannot claim their own pool. Duplicate evidence URL, evidence content, incident hash and near-duplicate incident text (≥85% token overlap) are rejected across all claimants in the policy.
3. `adjudicate(policy_id, claim_id)` — validators independently re-fetch the hash-locked evidence, re-run the deterministic identity gate, and re-judge. The verdict schema is mandatory and exact: `covered, coverage, evidence_sufficient, proven_amount, reason` — no other keys, exact boolean/integer/string types, and no identity/unit assertion by the model. The model never outputs `proven_percent`; the contract derives the canonical 5-point band from the capped `proven_amount/claimed` (floor) and validators must agree exactly on every decision field including the band and the verified document fields, so wobble can never change the payout. Payout = `max(0, proven_amount - deductible)` after band flooring, always covered by the reservation, paid as pull credit. Any missing/null/mistyped/extra verdict field or inconsistent coverage → **UNDETERMINED**, retryable up to 3 attempts.
4. `appeal(...)` — exactly one appeal after a conclusive denial, claimant only, new hash-locked evidence required, re-reserved before re-judgement. The original incident/event/asset/serial/unit stay locked; the appeal note is stored separately and cannot overwrite them or rescue a wrong document. Inconclusive appeal judgement does not consume the appeal.
5. `top_up(policy_id)` anytime. `withdraw_pool_remainder(policy_id)` only after policy end, only the unreserved remainder, and never while any claim is FILED/UNDETERMINED. A conclusive denial **earmarks** the appeal amount so later claims cannot occupy the money a timely appeal needs; the earmark expires with the appeal window (`expire_appeal_reservation`). Every evidence version (including the original replaced by an appeal) stays single-use. A live claim has a hard deadline (policy end + 30 days); after it anyone can `expire_undetermined_claim` — no payout, no denial, reservation released — so UNDETERMINED can never lock the pool forever.

## Worked example

Pool 50,000, deductible 500, cap 10,000. Claim 8,000 with a verified `repair_total` of 6,000 → proven loss capped at 6,000 even if the model asserts 8,000 → payout 5,500. Wrong-event document → denied with zero payout, appealable once with a correct document. Missing structured identity → UNDETERMINED with the reservation held.

## Safety

- Deterministic structured-identity gate before any LLM call; identity is read from the document, never asserted by the model or inferred from substrings/prose.
- Content-checked consensus (re-fetch + re-verify + re-judge + exact canonical-band agreement), not range checks.
- Hash-locked evidence verified before any LLM call; swapped pages are `EVIDENCE_MISMATCH`.
- Inconclusive is never a denial; malformed AI output cannot deny or pay.
- Reservation at filing makes pool solvency arithmetic, not judgement.
- Missing/invalid block datetime reverts (fail closed).
- Accounting invariant on every money write: `deposited == held + credits + withdrawn`, residual 0.

## Repository

- `contracts/SureClaim.py` — the Intelligent Contract (protocol `sureclaim-v3.12`).
- `tests/` — 453 contract tests incl. adversarial consensus, structured-identity regressions (`tests/test_v35_regressions.py`), strict/closed-block parser regressions (`tests/test_v36_regressions.py` … `tests/test_v39_regressions.py`) and digit-free-prose/itemised regressions (`tests/test_v310_regressions.py`) split-currency/calendar/acronym regressions (`tests/test_v311_regressions.py`) and split-currency substring regressions (`tests/test_v312_regressions.py`: 50 failed / 2 passed on v3.11 code), reservation blocking and accounting. Run with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests -q` (the genlayer-test plugin clears `artifacts/`).
- `docs/` — demo evidence pages. `artifacts/evidence-v312.json` — Studionet deploy + demo evidence (correct AC/IT prose vs split-currency-plus-next-sentence documents vs wrong-event/appeal on one policy, finality, residual 0).

Testnet-oriented reference implementation; no real funds required or used.
