# SURECLAIM

**Warranty / insurance claim adjudication as a GenLayer Intelligent Contract (v3.4).**

Claim decisions are natural-language judgements over evidence: is this peril covered, does an exclusion apply, how much of the loss is actually proven? SureClaim splits the work: consensus LLM judgement answers only the judgement questions under a strict mandatory schema (below), while deterministic code applies deductible, per-claim cap, reservation, pool solvency and payout. The model never sets the payout amount; claimed amount, deductible and cap are in the prompt so proven share is judged against the real money at stake.

## Lifecycle

1. `create_policy(policy_id, title, terms, exclusions, deductible, per_claim_cap, duration_secs, unit)` payable — funds the pool; terms/exclusions hash-locked and immutable; one locked `unit` for the whole policy, never converted.
2. `file_claim(policy_id, claim_id, claimed_amount, incident, evidence_url, pinned_quote, evidence_sha256, event_id, asset_id, serial_number, unit)` — event/asset/serial/original incident locked at filing (single-use per policy), unit must equal the policy unit — amount clamped to cap and **reserved inside the pool at filing**. Owner cannot claim their own pool. Duplicate evidence URL, evidence content, incident hash and near-duplicate incident text (≥85% token overlap) are rejected across all claimants in the policy.
3. `adjudicate(policy_id, claim_id)` — validators independently re-fetch the hash-locked evidence and re-judge. The verdict schema is mandatory and exact: `covered, same_event, same_asset, coverage, evidence_sufficient, proven_amount, unit, reason` — no other keys, exact boolean/integer/string types. The model never outputs `proven_percent`; the contract derives the canonical 5-point band from `proven_amount/claimed` (floor) and validators must agree exactly on every decision field including the band, so wobble can never change the payout. Payout = `max(0, proven_amount - deductible)` after band flooring, always covered by the reservation, paid as pull credit. Any missing/null/mistyped/extra field, wrong unit, or inconsistent coverage → **UNDETERMINED**: not denied, no payout, appeal not consumed, reservation held, retryable up to 3 attempts. Identity is never inferred: no serial-substring matching (a locked serial present only inside a longer token, e.g. SN-c1 in SN-c10, is a deterministic mismatch), no defaulting a missing unit to the locked unit, no deriving amount from a model-declared percent.
4. `appeal(...)` — exactly one appeal after a conclusive denial, claimant only, new hash-locked evidence required, re-reserved before re-judgement. Inconclusive appeal judgement does not consume the appeal.
5. `top_up(policy_id)` anytime. `withdraw_pool_remainder(policy_id)` only after policy end, only the unreserved remainder, and never while any claim is FILED/UNDETERMINED. A conclusive denial **earmarks** the appeal amount so later claims cannot occupy the money a timely appeal needs; the earmark expires with the appeal window (`expire_appeal_reservation`). Every evidence version (including the original replaced by an appeal) stays single-use. A live claim has a hard deadline (policy end + 30 days); after it anyone can `expire_undetermined_claim` — no payout, no denial, reservation released — so UNDETERMINED can never lock the pool forever.

## Worked example

Pool 50,000, deductible 500, cap 10,000. Claim 8,000, evidence proves 75% → proven loss 6,000 → payout 5,500. Excluded cause → proven 0% → denied, appealable once with new evidence.

## Safety

- Content-checked consensus (re-fetch + re-judge + exact canonical-band agreement), not range checks.
- Hash-locked evidence verified before any LLM call; swapped pages are `EVIDENCE_MISMATCH`.
- Inconclusive is never a denial; malformed AI output cannot deny or pay.
- Reservation at filing makes pool solvency arithmetic, not judgement.
- Missing/invalid block datetime reverts (fail closed).
- Accounting invariant on every money write: `deposited == held + credits + withdrawn`, residual 0.

## Repository

- `contracts/SureClaim.py` — the Intelligent Contract (protocol `sureclaim-v3.4`).
- `tests/test_sureclaim.py` + `tests/stub_genlayer.py` — 156 contract tests incl. adversarial consensus, reservation blocking and accounting.
- `docs/` — demo evidence pages. `artifacts/evidence-v34.json` — Studionet deploy + demo evidence.

Testnet-oriented reference implementation; no real funds required or used.
