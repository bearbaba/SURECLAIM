# SURECLAIM — Portal submission draft (Intelligent Contracts)

One-liner: Warranty/insurance claims judged by validator consensus over hash-locked evidence, with deductible, cap, reservation and payout kept deterministic.

Description: Sponsor funds a pool with immutable terms/exclusions, deductible and per-claim cap. Filing a claim reserves its clamped amount so live claims can never be drained by sponsor withdrawal. Validators re-fetch hash-locked evidence and re-judge coverage and proven share (claimed amount, deductible and cap are in the prompt), under a strict mandatory verdict schema (covered, same_event, same_asset, coverage, evidence_sufficient, proven_amount, unit, reason — missing/mistyped fields are UNDETERMINED, identity and unit are never inferred or defaulted), agreeing exactly on every decision field and the canonical 5-point proven band derived by the contract from proven_amount, so validator wobble cannot change the payout. Fetch/AI/schema failures are UNDETERMINED and retryable, never denials; one appeal with new evidence after conclusive denial. Duplicate evidence/incidents are rejected across claimants.

Evidence: GitHub repo, 156 contract tests, Studionet contract + demo transactions in artifacts/evidence-v34.json.
Contract: https://explorer-studio.genlayer.com/address/0x1eB3D05A87C55E24Aa0a84C08BA5db6c47173715
