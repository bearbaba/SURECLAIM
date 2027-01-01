"""v3.2: appeal retry blocked after hard deadline; reservation and
earmark released exactly once on every path."""
import pytest
import stub_genlayer as stub
from test_sureclaim import (Harness, verdict, gl, sc, OWNER, ALICE,
                            DAVE, T0, PAGE2, PIN2, HASH2)

DAY = 86400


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


def appeal_undetermined(h):
    denied(h)
    assert appeal(h, None, page=Exception("down")) == "UNDETERMINED"
    assert h.get_claim()["status"] == "APPEAL_UNDETERMINED"


# 1
def test_appeal_retry_after_hard_deadline_blocked(h):
    appeal_undetermined(h)
    hard = h.get_claim()["hard_deadline"]
    with pytest.raises(sc.gl.vm.UserError):
        appeal(h, verdict(True, 75), now=hard + 1)
    assert h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000


# 2
def test_appeal_retry_at_hard_deadline_ok(h):
    appeal_undetermined(h)
    hard = h.get_claim()["hard_deadline"]
    assert appeal(h, verdict(True, 75), now=hard) == "APPROVED"
    assert h.credit(ALICE) == 5500
    assert h.policy()["reserved"] == 0


# 3
def test_expire_after_blocked_appeal_releases_once(h):
    appeal_undetermined(h)
    hard = h.get_claim()["hard_deadline"]
    h.as_user(DAVE, now=hard + 1)
    assert h.c.expire_undetermined_claim("p1", "c1") == "EXPIRED"
    assert h.policy()["reserved"] == 0
    with pytest.raises(sc.gl.vm.UserError):
        h.c.expire_undetermined_claim("p1", "c1")
    assert h.policy()["reserved"] == 0
    h.assert_conserved()


# 4
def test_expire_appeal_earmark_once(h):
    denied(h)
    h.as_user(DAVE, now=T0 + 100 + 30 * DAY + 1)
    assert h.c.expire_appeal_reservation("p1", "c1") == "EXPIRED"
    assert h.policy()["appeal_earmarked"] == 0
    with pytest.raises(sc.gl.vm.UserError):
        h.c.expire_appeal_reservation("p1", "c1")
    assert h.policy()["appeal_earmarked"] == 0


# 5
def test_withdraw_remainder_no_double_earmark_release(h):
    denied(h)
    h.as_user(DAVE, now=T0 + 100 + 30 * DAY + 1)
    h.c.expire_appeal_reservation("p1", "c1")
    h.as_user(OWNER, now=T0 + 100 + 30 * DAY + 2)
    assert h.c.withdraw_pool_remainder("p1") == 50000
    assert h.policy()["appeal_earmarked"] == 0
    h.assert_conserved()


# 6
def test_appeal_success_reservation_released_once(h):
    denied(h)
    assert appeal(h, verdict(True, 75)) == "APPROVED"
    assert h.policy()["reserved"] == 0
    with pytest.raises(sc.gl.vm.UserError):
        appeal(h, verdict(True, 75), now=T0 + 300)
    assert h.policy()["reserved"] == 0
    assert h.credit(ALICE) == 5500


# 7
def test_expire_undetermined_twice_rejected(h):
    h.create_scaled(); h.claim()
    assert h.adjudicate(None, page=Exception("x")) == "UNDETERMINED"
    hard = h.get_claim()["hard_deadline"]
    h.as_user(DAVE, now=hard + 1)
    assert h.c.expire_undetermined_claim("p1", "c1") == "EXPIRED"
    with pytest.raises(sc.gl.vm.UserError):
        h.c.expire_undetermined_claim("p1", "c1")
    assert h.policy()["reserved"] == 0


# 8
def test_denied_earmark_not_doubled_by_readjudicate(h):
    denied(h)
    assert h.policy()["appeal_earmarked"] == 8000
    with pytest.raises(sc.gl.vm.UserError):
        h.adjudicate(verdict(False, 0), now=T0 + 300)
    assert h.policy()["appeal_earmarked"] == 8000
    assert h.policy()["reserved"] == 0
