# SURECLAIM — Portal submission draft (Intelligent Contracts)

One-liner: Warranty/insurance claims judged by validator consensus over hash-locked evidence, with deductible, cap, reservation and payout kept deterministic.

Description: Sponsor funds a pool with immutable terms/exclusions, deductible and per-claim cap. Filing a claim reserves its clamped amount so live claims can never be drained by sponsor withdrawal. Validators re-fetch hash-locked evidence and re-judge coverage and proven share (claimed amount, deductible and cap are in the prompt), agreeing exactly on the canonical 5-point proven band, so validator wobble cannot change the payout. Fetch/AI/schema failures are UNDETERMINED and retryable, never denials; one appeal with new evidence after conclusive denial. Duplicate evidence/incidents are rejected across claimants.

Evidence: GitHub repo, 129 contract tests, Studionet contract + demo transactions in artifacts/evidence-v33.json.
Contract: https://explorer-studio.genlayer.com/address/0xA61ecA7E368e78624734af7A1929f90EAc465f4D
