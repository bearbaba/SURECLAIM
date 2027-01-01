"""v3.9 P0s from ChatGPT v3.8 review.

1. Expression after a valid unit still paid when the operand
   was multi-digit, parenthesised or a word: 8000 CREDITS
   divided by 10, 8000 CREDITS / (2), 8000 CREDITS / two.
2. Conflicting currency outside the block still paid with
   other separators: Invoice total USD=8000, Total due
   USD (8000), Total due 8000 US dollars, Final amount
   8000-USD.

v3.9 format: one closed structured block between
SURECLAIM_BEGIN and SURECLAIM_END, exactly five fields, one
plain integer amount, one canonical unit, nothing else inside
the block. Prose outside the block is whitelisted: no currency
code/word/symbol, no arithmetic operator or operator word, no
financial data at all. Anything else is UNDETERMINED, zero
payout, reservation held, direct and appeal, both units, even
when the AI asserts approval.
"""
import pytest
import stub_genlayer as stub
from test_sureclaim import Harness, gl, ALICE, T0
from test_v35_regressions import ai_true, doc, page


@pytest.fixture()
def h():
    return Harness()


def run(h, text, unit="WEI"):
    body, pin, ev_hash = page(text)
    h.create_scaled(unit=unit)
    h.claim(pin=pin, ev_hash=ev_hash, unit=unit)
    out = h.adjudicate(ai_true(), page=body)
    if out == "UNDETERMINED":
        assert h.credit(ALICE) == 0
        assert h.policy()["reserved"] == 8000
        assert not h.get_claim()["appealed"]
    h.assert_conserved()
    return out


def appeal(h, text):
    body, pin, ev_hash = page(text)
    stub.queue_judgement(gl, body, ai_true())
    h.as_user(ALICE, now=T0 + 200)
    return h.c.appeal("p1", "c1", "https://example.com/appeal-v39",
                      "technician report attached", pin, ev_hash)


def variant(unit, kind):
    if kind == "divided10":
        return doc(unit=unit).replace(
            "repair_total 8000",
            "repair_total 8000 " + unit + " divided by 10")
    if kind == "paren_div":
        return doc(unit=unit).replace(
            "repair_total 8000",
            "repair_total 8000 " + unit + " / (2)")
    if kind == "word_div":
        return doc(unit=unit).replace(
            "repair_total 8000",
            "repair_total 8000 " + unit + " / two")
    if kind == "usd_equals":
        return doc(unit=unit, extra="Invoice total USD=8000.")
    if kind == "usd_paren_amount":
        return doc(unit=unit, extra="Total due USD (8000).")
    if kind == "us_dollars":
        return doc(unit=unit, extra="Total due 8000 US dollars.")
    if kind == "hyphen_usd":
        return doc(unit=unit, extra="Final amount 8000-USD.")
    raise AssertionError(kind)


KINDS = ["divided10", "paren_div", "word_div", "usd_equals",
         "usd_paren_amount", "us_dollars", "hyphen_usd"]


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("kind", KINDS)
def test_v39_direct_undetermined(h, unit, kind):
    assert run(h, variant(unit, kind), unit=unit) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("kind", KINDS)
def test_v39_appeal_undetermined(h, unit, kind):
    assert run(h, doc(unit=unit, event="evt-warehouse-999"),
               unit=unit) == "DENIED"
    assert appeal(h, variant(unit, kind)) == "UNDETERMINED"
    c = h.get_claim()
    assert c["status"] == "APPEAL_UNDETERMINED"
    assert c["payout"] == 0 and h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000
    h.assert_conserved()


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
def test_v39_correct_still_approved(h, unit):
    assert run(h, doc(unit=unit), unit=unit) == "APPROVED"
    assert h.credit(ALICE) == 7500


def test_version_token_prose_undetermined_v310(h):
    # v3.10: prose outside the blocks carries no digits at all;
    # version/invoice tokens belong in the metadata block.
    text = doc(extra="Report v39 attached for review.")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0
