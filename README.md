# SURECLAIM

**Warranty / insurance claim adjudication as a GenLayer Intelligent Contract (v3.1).**

Claim decisions are natural-language judgements over evidence: is this peril covered, does an exclusion apply, how much of the loss is actually proven? SureClaim splits the work: consensus LLM judgement answers only covered-or-not and the proven percentage, while deterministic code applies deductible, per-claim cap, reservation, pool solvency and payout. The model never sets the payout amount; claimed amount, deductible and cap are in the prompt so proven share is judged against the real money at stake.

## Lifecycle

1. `create_policy(policy_id, title, terms, exclusions, deductible, per_claim_cap, duration_secs)` payable — funds the pool; terms/exclusions hash-locked and immutable.
2. `file_claim(policy_id, claim_id, claimed_amount, incident, evidence_url, pinned_quote, evidence_sha256)` — amount clamped to cap and **reserved inside the pool at filing**. Owner cannot claim their own pool. Duplicate evidence URL, evidence content, incident hash and near-duplicate incident text (≥85% token overlap) are rejected across all claimants in the policy.
3. `adjudicate(policy_id, claim_id)` — validators independently re-fetch the hash-locked evidence and re-judge; proven share is canonicalized to a 5-point band (floor) and agreement requires the same covered verdict and **exact** agreement on the canonical band, so a ±15 raw wobble can never change the payout. Payout = `max(0, claimed*proven_percent/100 - deductible)`, always covered by the reservation, paid as pull credit. Fetch/pin/evidence/AI/schema failure → **UNDETERMINED**: not denied, no payout, appeal not consumed, reservation held, retryable up to 3 attempts.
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

- `contracts/SureClaim.py` — the Intelligent Contract (protocol `sureclaim-v3.1`).
- `tests/test_sureclaim.py` + `tests/stub_genlayer.py` — 109 contract tests incl. adversarial consensus, reservation blocking and accounting.
- `docs/` — demo evidence pages. `artifacts/evidence-v31.json` — Studionet deploy + demo evidence.

Testnet-oriented reference implementation; no real funds required or used.
