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

## P0 fix in v3.5 (deterministic document identity)

v3.4 verified the verdict schema but not identity itself: `same_event`/`same_asset`/`unit` were model assertions, and the only deterministic check caught a locked token present solely as a substring of a longer token. Adversarial probe on v3.4: a document for a wrong event/asset/serial in USD, with leader+validator both asserting identity true, was APPROVED with payout 7,500; a document with no structured identity at all paid the same. v3.5: the evidence document must carry structured `event_id`/`asset_id`/`serial_number`/`unit`/`repair_total` fields, parsed and exact-matched against the locked claim/policy unit before any LLM call. Single wrong value → conclusive DENIED, zero payout, appealable with a corrected document. Missing, malformed (non-integer `repair_total`) or multiple conflicting values → UNDETERMINED with the reservation held and the appeal unconsumed. The AI verdict schema no longer contains identity/unit fields at all (`covered, coverage, evidence_sufficient, proven_amount, reason`); the model judges only coverage/exclusions, evidence sufficiency and cost reasonableness, and `proven_amount` is capped at `min(claimed_amount, verified repair_total)`. Verified document fields are stored on the claim and included in validator agreement. 30 regressions in `tests/test_v35_regressions.py` (18 failed / 12 passed on v3.4 code; 182 total pass). Residual risk unchanged: a fabricated document with correct structured fields is still judged, not proven — hash-locking and identity binding stop wrong/swapped evidence, not forged invoices.


## P0 fix in v3.7 (strict structured-document parser)

Adversarial review of v3.5 showed the regex parser read partial tokens and ignored malformed/conflicting fields when a valid-looking field was also present: `repair_total 8000,00` read as 800 (payout 300), `repair_total 8000/2` read as 8000 (payout 7,500), `unit WEI` with `repair_total 8000 USD` paid, `serial_number SN-c1/9` read as SN-c1, and a second malformed `unit: "USD"` / `repair_total: "6000"` was ignored entirely; a contradiction past the 4,000-char excerpt could likewise be invisible. v3.7 requires exactly one structured block: each field name occurs exactly once in the whole document (duplicate keys reject, even identical or malformed), fields contiguous in canonical order with exact types and maximal tokens, no partial reads, no string-to-number coercion, no alternate separators (`unit: WEI`, `unit=WEI`), canonical uppercase unit only, `repair_total` a plain non-negative integer (no sign/decimal/separator/leading zero), and a unit token trailing the amount must match the unit field. Fetch scope is committed: an over-long body or visible text over the excerpt bound is inconclusive (UNDETERMINED, reservation held), never a silently truncated read. Anything ambiguous is UNDETERMINED with zero payout; a single well-formed wrong identity remains a conclusive DENIED. 40 regressions in `tests/test_v36_regressions.py` (25 failed / 15 passed on v3.5 code; 253 total pass; the one v3.5 test expecting identical duplicates to pass was updated to the strict rule). Residual risk unchanged: a fabricated document with one correct structured block is still judged, not proven.

## P0 fix in v3.7 (closed structured block)

Adversarial review of v3.6 showed a currency token trailing `repair_total` with punctuation bypassed the parser: `8000 USD,`, `USD;`, `(USD)`, `USD/month`, `USD:`, quoted USD, `USD!` and expression `8000 / 2` paid against a WEI/CREDITS policy, direct and on appeal. v3.7 closes the block instead of patching punctuation one by one: after `repair_total` the only allowed continuations are end of document, the exact unit token (optionally sentence-final), or an ordinary prose word; any punctuation, expression or currency attached to or following the amount is UNDETERMINED with zero payout and reservation held. Conflicting amount+currency data anywhere else in the document, in either order (`Paid 8000 USD`, `USD 8000`, `8000 dollars`), is likewise UNDETERMINED. 31 regressions in `tests/test_v37_regressions.py` (28 failed / 3 passed on v3.6 code; 253 total pass; the default test fixture's `8000 credits` prose against a WEI policy was corrected to WEI, as it is exactly the conflicting outside-block data now rejected). Residual risk unchanged: a fabricated document with one correct closed block is still judged, not proven.


## P0 fix in v3.9 (expression after unit, joined/symbol currency)

Adversarial review of v3.7 showed two bypasses: an expression after a valid unit (`repair_total 8000 CREDITS / 2`, `8000 divided by 2`, trailing `Final amount 8000 / 2`) and conflicting currency outside the block written joined, with a symbol, or after a colon (`Final amount 8000USD`, `Total due $8000`, `Invoice total USD:8000`) both paid, direct and on appeal. v3.9 scans the whole document for ambiguous financial data before any LLM call: spaced/attached arithmetic expressions, word operators and rates after an amount, amount+currency and currency+amount in joined/spaced/punctuated/colon forms, and currency symbols mapped against the document unit. Anything ambiguous is UNDETERMINED with zero payout and reservation held; itemised bare numbers with no currency or expression stay clean, and a single well-formed wrong identity remains a conclusive DENIED. 38 regressions in `tests/test_v38_regressions.py` (34 failed / 4 passed on v3.7 code; 322 total pass). Residual risk unchanged: a fabricated document with one correct closed block is still judged, not proven.


## P0 fix in v3.9 (closed block boundaries, prose whitelist)

Adversarial review of v3.8 showed expressions after a valid unit with multi-digit, parenthesised or word operands (`8000 CREDITS divided by 10`, `8000 CREDITS / (2)`, `8000 CREDITS / two`) and conflicting currency outside the block with other separators (`USD=8000`, `USD (8000)`, `8000 US dollars`, `8000-USD`) still paid, direct and on appeal. v3.9 does not patch separators: the structured block has explicit `SURECLAIM_BEGIN`/`SURECLAIM_END` boundaries, exactly five fields, one plain integer amount and one canonical unit with nothing else inside; prose outside is whitelisted to carry no financial data at all (no currency code/word/symbol, operator character or operator word, joined amount), so ambiguous financial data is UNDETERMINED with zero payout and reservation held whatever form it takes. 28 regressions in `tests/test_v39_regressions.py` (22 failed / 8 passed on v3.8 code; 322 total pass). Residual risk unchanged: a fabricated document with one correct closed block is still judged, not proven.

## P0 fix in v3.10 (digit-free prose, itemised sum, metadata formats)

Adversarial review of v3.9 showed conflicting amounts/currency in prose outside the closed block still paid when the blacklist missed the form: `Final amount 8000-7000`, `8000 \u2212 7000`, `8000 less 7000`, `Final amount 1000`, `Total due 8000ISK`, `8000 U.S.D.`, peso-sign and dong-letter amounts, direct and on appeal. v3.11 stops extending the blacklist: the document is identity block + required itemised block (`item <label> <integer>` entries, unique labels, sum exactly `repair_total`) + optional metadata block (`invoice_id`/`issued_date` in deterministic formats), and prose outside every block may carry no digits in any script, no financial symbols, no currency/operator words and no cardinal number words. Anything outside the supported format is UNDETERMINED with zero payout and reservation held; a well-formed wrong identity remains a conclusive DENIED. 45 regressions in `tests/test_v310_regressions.py` (39 failed / 4 passed on v3.9 code; 401 total pass). Residual risk unchanged: a fabricated document in the exact format is still judged, not proven.

## P0 fix in v3.11 (split currency declaration, real calendar dates, technical acronyms)

Adversarial review of v3.10 (ChatGPT 9.47/10) showed a currency declaration written split in prose, with no digit, still paid: `Invoice currency U.S.D.`, `All amounts denominated in U. S. D.` and `in U S D` approved against WEI and CREDITS policies, direct and on appeal, before and after the blocks, because single-letter sequences were never rejoined. v3.11 rejoins runs of single letters separated by dots, hyphens or spaces before the prose check and rejects when the rejoined form is a currency code or word, so a split unit declaration is UNDETERMINED with zero payout and reservation held. The same review found `issued_date 2027-02-31` approved under a 1-31 day bound — dates are now validated against the real calendar including leap years — and the false positive `Repaired by OEM` UNDETERMINED; exact repair-domain technical acronyms (OEM, CPU, GPU, LED, LCD, USB, …) are now allowed in prose. 34 regressions in `tests/test_v311_regressions.py` (31 failed / 3 passed on v3.10 code; 401 total pass). Residual risk unchanged: a fabricated document in the exact format is still judged, not proven.

## P0 fix in v3.12 (split currency hidden by next sentence, AC/IT acronyms)

Adversarial review of v3.11 (ChatGPT 9.49/10) showed the split-currency check rejoined a whole run of single letters and compared only the full joined form, so a natural next sentence starting with a single letter hid the code: `Invoice currency U.S.D. A technician inspected the device.` joined to USDA and `I confirm the repair.` joined to USDI, both APPROVED direct and on appeal, both units, before and after the blocks (48/48). v3.12 checks every contiguous substring of a separated-letter run against the currency codes and words, so a single letter before or after cannot hide a split declaration; it is UNDETERMINED with zero payout and reservation held. The same review noted the false positives `Replaced the AC adapter.` and `Repaired by the IT department.`; exact tokens AC and IT join the repair-domain technical acronyms allowed in prose. 52 regressions in `tests/test_v312_regressions.py` (50 failed / 2 passed on v3.11 code; 453 total pass). Residual risk unchanged: a fabricated document in the exact format is still judged, not proven.
