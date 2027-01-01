"""Deterministic payout tests mirroring contracts/SureClaim.py. Run: python tests/test_payout.py"""
def payout(claimed, cap, proven_percent, deductible, pool, reserved):
    amount = min(claimed, cap)
    proven = amount * proven_percent // 100
    return min(max(0, proven - deductible), pool - reserved)

def test_readme_example():
    assert payout(8000, 10000, 75, 500, 50000, 0) == 5500
def test_excluded_or_unproven():
    assert payout(8000, 10000, 0, 500, 50000, 0) == 0
def test_deductible_swallows_small_claim():
    assert payout(400, 10000, 100, 500, 50000, 0) == 0
def test_cap_and_solvency():
    assert payout(99999, 10000, 100, 0, 50000, 0) == 10000
    assert payout(10000, 10000, 100, 0, 3000, 2500) == 500
if __name__ == "__main__":
    test_readme_example(); test_excluded_or_unproven()
    test_deductible_swallows_small_claim(); test_cap_and_solvency()
    print("all payout tests passed")
