# SURECLAIM

**Warranty / insurance claim adjudication as a GenLayer Intelligent Contract.**

Claim decisions are natural-language judgements over evidence: is this peril covered, does an exclusion apply, how much of the loss is actually proven? A deterministic contract cannot read a repair invoice or a police report; a single offchain adjuster is exactly the conflict of interest claimants distrust. SureClaim splits the work:

- **Consensus LLM judgement** answers only: covered or not, and what percentage of the claimed loss the evidence proves.
- **Deterministic contract code** applies the deductible, per-claim cap, pool solvency and payout. The model never sets the payout amount.

## Lifecycle

1. `create_policy(title, terms, exclusions, deductible, per_claim_cap, duration_seconds)` payable — `msg.value` funds the coverage pool. Terms and exclusions are published onchain before any claim exists.
2. `file_claim(policy_id, claimed_amount, incident, evidence_url)` — amount clamped to the cap at filing; owner cannot claim their own pool; the same evidence URL cannot be replayed by the same claimant.
3. `adjudicate(claim_id)` — evidence is web-fetched and judged against terms + exclusions. Payout = `max(0, claimed * proven_percent/100 - deductible)`, bounded by the unreserved pool. Approved payouts become pull-based credits (`withdraw()`); denials store the rationale onchain.
4. `appeal(claim_id, new_evidence_url, note)` — exactly one appeal, claimant only, new evidence required. Neither side can grind the model with repeated submissions.
5. `top_up(policy_id)` anytime; `withdraw_pool_remainder(policy_id)` after policy end returns only the unreserved remainder — approved credits stay reserved forever.

## Worked example

Pool 50,000, deductible 500, cap 10,000. Claim 8,000 for a covered repair; evidence proves 75% → proven loss 6,000 → payout 5,500. Same claim with an excluded cause → proven 0% → denied with rationale, appealable once with new evidence.

## Safety

- Proven share bounded 0–100, validator-checked; malformed verdicts deny safely (no payout) and remain appealable.
- Evidence/incident text is untrusted data: prompts ignore embedded instructions; only a fixed JSON schema is accepted.
- Pool solvency is arithmetic, not judgement: payouts can never exceed the unreserved pool.

## Repository

- `contracts/SureClaim.py` — Intelligent Contract (GenLayer Python, runner v0.2.16).
- `tests/test_payout.py` — deterministic payout arithmetic tests.

Testnet-oriented reference implementation; deploy via GenLayer Studio / CLI on studionet. No real funds required.
