"""v3.8 P0s from ChatGPT v3.7 review.

1. Expression AFTER a valid unit still paid: repair_total
   8000 WEI / 2, 8000 divided by 2, and a trailing
   "Final amount 8000 / 2" sentence.
2. Conflicting currency outside the block still paid when
   written joined / symbol / colon: Final amount 8000USD,
   Total due $8000, Invoice total USD:8000.
All must be UNDETERMINED, zero payout, reservation held,
direct and appeal, even when the AI asserts approval.
"""
import pytest
import stub_genlayer as stub
from test_sureclaim import Harness, gl, ALICE, T0
from test_v35_regressions import ai_true, doc, page, run


@pytest.fixture()
def h():
    return Harness()


def appeal(h, llm, text):
    body, pin, ev_hash = page(text)
    stub.queue_judgement(gl, body, llm)
    h.as_user(ALICE, now=T0 + 200)
    return h.c.appeal("p1", "c1", "https://example.com/appeal-v38",
                      "technician report attached", pin, ev_hash)


EXPRESSIONS = [
    "8000 WEI / 2",
    "8000 WEI divided by 2",
    "8000 divided by 2",
    "8000 WEI. Final amount 8000 / 2.",
    "8000 WEI + 0",
    "8000 WEI * 1",
    "8000 WEI - 0",
    "8000 WEI per month",
    "8000 WEI/month",
]


@pytest.mark.parametrize("amount", EXPRESSIONS)
def test_expression_after_unit_direct_undetermined(h, amount):
    text = doc().replace("repair_total 8000",
                         "repair_total " + amount)
    assert run(h, ai_true(), text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("amount", EXPRESSIONS)
def test_expression_after_unit_appeal_undetermined(h, amount):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    text = doc().replace("repair_total 8000",
                         "repair_total " + amount)
    assert appeal(h, ai_true(), text) == "UNDETERMINED"
    c = h.get_claim()
    assert c["status"] == "APPEAL_UNDETERMINED"
    assert c["payout"] == 0 and h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000
    h.assert_conserved()


OUTSIDE = [
    "Final amount 8000USD.",
    "Total due $8000.",
    "Invoice total USD:8000.",
    "Final amount 8000USD today.",
    "Total due $ 8000 today.",
    "Total due USD8000 today.",
    "Charged \u20ac8000 for parts.",
    "Total due 8000$.",
    "Invoice total:8000 USD.",
]


@pytest.mark.parametrize("extra", OUTSIDE)
def test_joined_currency_outside_direct_undetermined(h, extra):
    assert run(h, ai_true(), doc(extra=extra)) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("extra", OUTSIDE)
def test_joined_currency_outside_appeal_undetermined(h, extra):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    assert appeal(h, ai_true(),
                  doc(extra=extra)) == "UNDETERMINED"
    c = h.get_claim()
    assert c["payout"] == 0 and h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000
    h.assert_conserved()


def test_correct_still_approved(h):
    assert run(h, ai_true(), doc()) == "APPROVED"
    assert h.credit(ALICE) == 7500


def test_exact_unit_prose_undetermined_v39(h):
    text = doc().replace("repair_total 8000",
                         "repair_total 8000 WEI.")
    assert run(h, ai_true(), text) == "UNDETERMINED"  # v3.9: no trailing unit inside closed block
    assert h.credit(ALICE) == 0
