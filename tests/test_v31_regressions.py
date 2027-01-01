"""v3.1 regressions: 4 ChatGPT P0s (payout-band consensus, appeal
reservation occupation, original-evidence reuse, UNDETERMINED
locking the pool forever)."""
import pytest
import stub_genlayer as stub
from test_sureclaim import (Harness, verdict, gl, sc, OWNER, ALICE, BOB,
                            CAROL, DAVE, T0, PAGE, PAGE2, PIN, PIN2,
                            HASH, HASH2, INCIDENT, INCIDENT_B)

DAY = 86400
INCIDENT_C = ("Water pipe burst above the office flooding the laptop "
              "dock and destroying the main board overnight completely.")


@pytest.fixture()
def h():
    return Harness()


def appeal(h, llm, page=PAGE2, now=T0 + 200):
    stub.queue_judgement(gl, page, llm)
    h.as_user(ALICE, now=now)
    return h.c.appeal("p1", "c1", "https://example.com/appeal",
                      "new report", PIN2, HASH2)


# P0-1: +/-15 proven spread must not change payout: proven_percent
# is canonicalized to a 5-point band, consensus exact on the band.
@pytest.mark.parametrize("leader,validator", [(75, 60), (75, 65),
                                              (75, 69), (50, 35)])
def test_proven_band_disagreement_aborts(h, leader, validator):
    h.create_scaled(); h.claim()
    with pytest.raises(sc.gl.vm.UserError):
        h.adjudicate((verdict(True, leader), verdict(True, validator)))
    assert h.get_claim()["status"] == "FILED"
    assert h.credit(ALICE) == 0


def test_proven_same_band_agrees_canonical_payout(h):
    h.create_scaled(); h.claim()
    assert h.adjudicate((verdict(True, 79),
                         verdict(True, 76))) == "APPROVED"
    c = h.get_claim()
    assert c["proven_percent"] == 75 and c["payout"] == 5500


@pytest.mark.parametrize("pct,canon,payout", [
    (79, 75, 5500), (74, 70, 5100), (99, 95, 7100), (100, 100, 7500),
])
def test_proven_canonicalized_down(h, pct, canon, payout):
    h.create_scaled(); h.claim()
    h.adjudicate(verdict(True, pct))
    c = h.get_claim()
    assert c["proven_percent"] == canon and c["payout"] == payout


# P0-2: denial earmarks the appeal amount; later claims cannot
# occupy it, so a timely appeal can always re-reserve.
def test_appeal_reservation_cannot_be_occupied(h):
    h.create(pool=16000, deductible=500, cap=10000)
    h.claim()  # 8000
    assert h.adjudicate(verdict(False, 0)) == "DENIED"
    h.claim(BOB, "c2", incident=INCIDENT_B, pin=PIN, ev_hash="b" * 64)
    with pytest.raises(sc.gl.vm.UserError):
        h.claim(CAROL, "c3", incident=INCIDENT_C,
                url="https://example.com/c3", pin=PIN,
                ev_hash="a" * 64)
    assert appeal(h, verdict(True, 75)) == "APPROVED"
    assert h.credit(ALICE) == 5500
    h.assert_conserved()


def test_appeal_earmark_expires_with_window(h):
    h.create_scaled(); h.claim()
    assert h.adjudicate(verdict(False, 0)) == "DENIED"
    assert h.policy()["appeal_earmarked"] == 8000
    h.as_user(DAVE, now=T0 + 100 + 30 * DAY + 1)
    assert h.c.expire_appeal_reservation("p1", "c1") == "EXPIRED"
    assert h.policy()["appeal_earmarked"] == 0
    h.as_user(OWNER, now=T0 + 100 + 30 * DAY + 2)
    assert h.c.withdraw_pool_remainder("p1") == 50000
    h.assert_conserved()


# P0-3: original evidence stays single-use after an appeal swaps it.
def test_original_evidence_reuse_after_appeal_rejected(h):
    h.create_scaled(); h.claim()
    assert h.adjudicate(verdict(False, 0)) == "DENIED"
    assert appeal(h, verdict(True, 75)) == "APPROVED"
    with pytest.raises(sc.gl.vm.UserError):
        h.claim(BOB, "c2", incident=INCIDENT_B)  # original url+hash
    with pytest.raises(sc.gl.vm.UserError):
        h.claim(BOB, "c2", incident=INCIDENT_B,
                url="https://example.com/other")  # original hash
    with pytest.raises(sc.gl.vm.UserError):
        h.claim(BOB, "c2", incident=INCIDENT_B, pin=PIN2,
                ev_hash=HASH2)  # appeal url c1/appeal differs, hash used


# P0-4: UNDETERMINED has a hard deadline; after it anyone can expire
# the claim, releasing the reservation (no payout, no denial).
def test_undetermined_expires_after_hard_deadline(h):
    h.create_scaled(); h.claim()
    for i in range(3):
        assert h.adjudicate(None, page=Exception("x"),
                            now=T0 + 100 + i * 601) == "UNDETERMINED"
    hard = h.get_claim()["hard_deadline"]
    h.as_user(DAVE, now=hard)
    with pytest.raises(sc.gl.vm.UserError):
        h.c.expire_undetermined_claim("p1", "c1")
    h.as_user(DAVE, now=hard + 1)
    assert h.c.expire_undetermined_claim("p1", "c1") == "EXPIRED"
    c = h.get_claim()
    assert c["status"] == "EXPIRED" and c["payout"] == 0
    assert h.policy()["reserved"] == 0
    h.as_user(OWNER, now=hard + 2)
    assert h.c.withdraw_pool_remainder("p1") == 50000
    h.assert_conserved()


def test_filed_never_judged_expires(h):
    h.create_scaled(); h.claim()
    hard = h.get_claim()["hard_deadline"]
    assert hard == T0 + 30 * DAY + 30 * DAY  # policy end + 30d grace
    h.as_user(DAVE, now=hard + 1)
    assert h.c.expire_undetermined_claim("p1", "c1") == "EXPIRED"
    assert h.policy()["reserved"] == 0


def test_appeal_undetermined_expires(h):
    h.create_scaled(); h.claim()
    assert h.adjudicate(verdict(False, 0)) == "DENIED"
    assert appeal(h, None, page=Exception("down")) == "UNDETERMINED"
    hard = h.get_claim()["hard_deadline"]
    h.as_user(DAVE, now=hard + 1)
    assert h.c.expire_undetermined_claim("p1", "c1") == "EXPIRED"
    assert h.policy()["reserved"] == 0
    h.assert_conserved()


def test_expire_settled_claim_rejected(h):
    h.create_scaled(); h.claim()
    h.adjudicate(verdict(True, 75))
    h.as_user(DAVE, now=T0 + 61 * DAY)
    with pytest.raises(sc.gl.vm.UserError):
        h.c.expire_undetermined_claim("p1", "c1")


def test_expire_before_hard_deadline_rejected(h):
    h.create_scaled(); h.claim()
    h.as_user(DAVE, now=T0 + 31 * DAY)
    with pytest.raises(sc.gl.vm.UserError):
        h.c.expire_undetermined_claim("p1", "c1")
    assert h.policy()["reserved"] == 8000


def test_earmark_not_in_remainder_during_window(h):
    h.create_scaled(); h.claim()
    assert h.adjudicate(verdict(False, 0)) == "DENIED"
    # appeal window still open: remainder blocked entirely
    h.as_user(OWNER, now=T0 + 30 * DAY + 50)
    with pytest.raises(sc.gl.vm.UserError):
        h.c.withdraw_pool_remainder("p1")
    assert h.policy()["appeal_earmarked"] == 8000
