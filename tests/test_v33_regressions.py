"""v3.3 P0: event/asset/serial/incident/unit locked at filing;
appeal keeps the original incident; verdict must confirm
same_event/same_asset, exact locked unit (no conversion) and a
proven_amount whose ratio to claimed is invariant with the band."""
import pytest
import stub_genlayer as stub
from test_sureclaim import (Harness, verdict, gl, sc, OWNER, ALICE,
                            BOB, DAVE, T0, INCIDENT, INCIDENT_B,
                            PAGE, PAGE2, PIN, PIN2, HASH, HASH2)


@pytest.fixture()
def h():
    return Harness()


def denied(h):
    h.create_scaled(); h.claim()
    assert h.adjudicate(verdict(False, 0)) == "DENIED"


def appeal(h, llm, page=PAGE2, now=T0 + 200):
    stub.queue_judgement(gl, page, llm)
    h.as_user(ALICE, now=now)
    return h.c.appeal("p1", "c1", "https://example.com/appeal",
                      "new report", PIN2, HASH2)


# 1
def test_locked_fields_stored(h):
    h.create_scaled(); h.claim()
    c = h.get_claim()
    assert c["event_id"] == "evt-c1"
    assert c["asset_id"] == "asset-c1"
    assert c["serial_number"] == "SN-c1"
    assert c["unit"] == "WEI"
    assert c["original_incident"] == INCIDENT
    assert h.policy()["unit"] == "WEI"


# 2
def test_duplicate_event_rejected(h):
    h.create_scaled(); h.claim()
    with pytest.raises(sc.gl.vm.UserError):
        h.claim(who=BOB, claim_id="c2", incident=INCIDENT_B,
                url="https://example.com/c2", pin=PIN2, ev_hash=HASH2,
                event_id="evt-c1")


# 3
def test_duplicate_asset_serial_rejected(h):
    h.create_scaled(); h.claim()
    with pytest.raises(sc.gl.vm.UserError):
        h.claim(who=BOB, claim_id="c2", incident=INCIDENT_B,
                url="https://example.com/c2", pin=PIN2, ev_hash=HASH2,
                asset_id="asset-c1", serial_number="SN-c1")


# 4
def test_appeal_keeps_original_incident(h):
    denied(h)
    assert appeal(h, verdict(True, 75)) == "APPROVED"
    c = h.get_claim()
    assert c["incident"] == INCIDENT
    assert c["original_incident"] == INCIDENT
    assert c["appeal_note"] == "new report"
    assert c["event_id"] == "evt-c1" and c["unit"] == "WEI"


# 5
def test_wrong_event_denied_no_payout(h):
    h.create_scaled(); h.claim()
    out = h.adjudicate(verdict(True, 75, same_event=False))
    assert out == "DENIED"
    assert h.credit(ALICE) == 0
    assert h.get_claim()["payout"] == 0


# 6
def test_wrong_asset_denied_no_payout(h):
    denied(h)
    out = appeal(h, verdict(True, 75, same_asset=False))
    assert out == "DENIED"
    assert h.credit(ALICE) == 0


# 7
def test_wrong_unit_undetermined_not_denied(h):
    h.create_scaled(); h.claim()
    out = h.adjudicate(verdict(True, 75, unit="USD"))
    assert out == "UNDETERMINED"
    assert h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000
    assert h.get_claim()["status"] == "UNDETERMINED"


# 8
def test_proven_amount_ratio_invariant_by_construction(h):
    # Model says 75% but proven_amount 1000/8000: percent is
    # derived from amount (12% -> band 10), never trusted.
    h.create_scaled(); h.claim()
    out = h.adjudicate(verdict(True, 75, proven_amount=1000))
    assert out == "APPROVED"
    c = h.get_claim()
    assert c["proven_percent"] == 10
    assert c["proven_amount"] == 800
    assert c["payout"] == 300 and h.credit(ALICE) == 300


# 9
def test_proven_amount_over_claimed_undetermined(h):
    h.create_scaled(); h.claim()
    out = h.adjudicate(verdict(True, 100, proven_amount=9000))
    assert out == "UNDETERMINED"
    assert h.credit(ALICE) == 0


# 10
def test_appeal_correct_event_asset_unit_approved(h):
    denied(h)
    out = appeal(h, verdict(True, 75, proven_amount=6000))
    assert out == "APPROVED"
    c = h.get_claim()
    assert c["proven_amount"] == 6000
    assert c["payout"] == 5500 and h.credit(ALICE) == 5500
    h.assert_conserved()


# 11
def test_claim_unit_must_match_policy_unit(h):
    h.create_scaled()
    with pytest.raises(sc.gl.vm.UserError):
        h.claim(unit="USD")
    assert h.policy()["reserved"] == 0


# 12
def test_consensus_disagreement_same_event_aborts(h):
    h.create_scaled(); h.claim()
    with pytest.raises(sc.gl.vm.UserError):
        h.adjudicate((verdict(True, 75, same_event=True),
                      verdict(True, 75, same_event=False)))
    assert h.get_claim()["status"] == "FILED"
    assert h.policy()["reserved"] == 8000
    assert h.credit(ALICE) == 0
