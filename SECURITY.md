# SURECLAIM security notes

## Trust model
- Claimants trust validator consensus on coverage/proven share within stated tolerance; terms, deductible, cap and reservation are deterministic and immutable.
- Sponsor trusts that payouts never exceed reservations and duplicate events cannot drain the pool twice.
- Deployer has no special powers: no owner override of claims, no sweep.

## P0 fixes in v2 (vs v1)
1. **Validator content check** — v1 only range-checked the leader verdict. v2 validators re-fetch + re-judge and must agree on covered, proven share ±15, and the same side of the payout threshold.
2. **Reserved pool protection** — v1 let the sponsor withdraw `pool - reserved` where FILED claims reserved nothing. v2 reserves the clamped claim amount at filing; remainder withdrawal is blocked while any claim is live and never touches reservations.
3. **Claimed amount in prompt** — v1 judged proven share without telling the model the amount/deductible/cap. v2 includes all three plus the payout formula.
4. **Anti-duplicate event/evidence** — canonical URL, evidence content hash, incident hash and near-duplicate incident text are single-use per policy across claimants (v1 only blocked same claimant + same URL string).
5. **UNDETERMINED retry** — fetch/AI/JSON failures no longer deny safely; they hold the reservation, keep the appeal, and retry within a bounded budget.
6. **`_now` fail-closed** — missing/invalid datetime reverts instead of returning 0.

## Residual risks (stated plainly)
- Evidence authenticity (a real-looking invoice for a fake incident) is judged, not proven; hash-locking stops page swaps, not fabricated documents.
- LLM variance beyond tolerance yields UNDETERMINED retries; after 3 attempts a claim stays live and keeps blocking remainder withdrawal until judged — liveness depends on evidence staying fetchable.
- Near-duplicate detection is token-based; paraphrased duplicate incidents with different evidence can still pass filing and rely on adjudication.
- Testnet demo only; not audited for mainnet value.

## P0 fixes in v3.1 (ChatGPT adversarial review)
1. **Payout-band consensus** — ±15 proven tolerance changed payout. Proven percent is canonicalized to a 5-point band (floor); validators must agree exactly on the band.
2. **Appeal reservation occupation** — denial released the reservation, later claims could occupy the pool and starve a timely appeal. Denial now earmarks the appeal amount (new claims and remainder withdrawal cannot touch it); earmark expires with the appeal window.
3. **Original evidence reuse** — appeal overwrote evidence url/hash, freeing the original for reuse. Full evidence history is kept and every version stays single-use per policy.
4. **UNDETERMINED locks pool forever** — live claims now have a hard deadline (policy end + 30 days, extended past appeal windows); after it anyone can expire the claim, releasing the reservation with no payout and no denial.
Regression tests: `tests/test_v31_regressions.py` (failed before, pass after; 109 total).

## P0 fixes in v3.3

- Appeal retry after the claim hard deadline is blocked; expire releases the reservation.
- Reservation/earmark released exactly once on settle, appeal, expire and remainder paths (`reservation_released` guard, reset on appeal re-reserve).
- 8 regressions (117 tests). Simulated itemised invoices in docs/invoice-full.html and docs/invoice-appeal.html.

## v3.3 locked identity and unit

`event_id`, `asset_id`, `serial_number`, original incident and the single policy `unit` are locked at filing; appeal keeps the original incident (note stored separately). The verdict must confirm `same_event`/`same_asset`, return `proven_amount` in the exact locked unit (no conversion; wrong unit is UNDETERMINED, never a denial), and the proven_amount/claimed ratio must match the proven_percent band. Wrong event/asset denies with zero payout. Event and asset/serial are single-use per policy.

## P0 fix in v3.4 (strict verdict schema)

v3.3's prompt asked only for `covered/proven_percent/reason` while the code needed `same_event/same_asset/proven_amount/unit` and inferred missing fields: serial substring in evidence implied same_event+same_asset (SN-c1 matched inside SN-c10), a missing unit defaulted to the locked unit (a USD invoice could pay as WEI/CREDITS), and a missing amount was derived from the model percent. v3.4: prompt and parser require the exact schema `covered, same_event, same_asset, coverage, evidence_sufficient, proven_amount, unit, reason` with exact types and no extra keys; the model never outputs percent (contract derives the band from proven_amount); any missing/null/mistyped field is UNDETERMINED with reservation held; a locked identity token present only as substring of a longer token is a deterministic mismatch; settle has no default-True identity or derived-amount fallback. 27 regressions in `tests/test_v34_regressions.py` (21 failed / 6 passed on v3.3 code; 156 total pass).
