"""v3.7 P0: closed structured block.

ChatGPT v3.6 review: currency token trailing repair_total with
punctuation (8000 USD, / USD; / (USD) / USD/month / USD: /
"USD" / USD!) and expression 8000 / 2 bypassed the parser and
paid. v3.7 closes the block: after repair_total the only allowed
continuation is the exact unit token (optionally sentence-final)
or ordinary prose; any currency/expression token attached to or
following the amount, and any conflicting amount+currency data
elsewhere in the document, is UNDETERMINED zero payout.
"""
import pytest
import stub_genlayer as stub
from test_sureclaim import Harness, gl, ALICE, T0
from test_v35_regressions import ai_true, doc, page, run


@pytest.fixture()
def h():
    return Harness()


VARIANTS = [
    "8000 USD,", "8000 USD;", "8000 (USD)", "8000 USD/month",
    "8000 USD:", "8000 \u201cUSD\u201d", "8000 USD!", "8000 / 2",
]


@pytest.mark.parametrize("amount", VARIANTS)
def test_punctuation_currency_direct_undetermined(h, amount):
    text = doc().replace("repair_total 8000",
                         "repair_total " + amount)
    assert run(h, ai_true(), text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def appeal(h, llm, text):
    body, pin, ev_hash = page(text)
    stub.queue_judgement(gl, body, llm)
    h.as_user(ALICE, now=T0 + 200)
    return h.c.appeal("p1", "c1", "https://example.com/appeal-v37",
                      "technician report attached", pin, ev_hash)


@pytest.mark.parametrize("amount", VARIANTS)
def test_punctuation_currency_appeal_undetermined(h, amount):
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


# conflicting financial data outside the block
@pytest.mark.parametrize("extra", [
    "Paid 8000 USD in cash.",
    "Paid 8000 (USD) in cash.",
    "Total due USD 8000 today.",
    "Charged 8000 dollars for parts.",
    "repair total was 8000 EUR.",
])
def test_conflicting_amount_outside_block_undetermined(h, extra):
    assert run(h, ai_true(), doc(extra=extra)) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("amount", [
    "8000 WEI,", "8000 WEI;", "8000 (WEI)", "8000 WEI/month",
    "8000 + 0", "8000 * 1", "8000 - 0",
])
def test_expression_or_punctuated_unit_undetermined(h, amount):
    # Even matching unit with punctuation/expression is ambiguous:
    # closed block allows only bare integer or integer + exact unit.
    text = doc().replace("repair_total 8000",
                         "repair_total " + amount)
    assert run(h, ai_true(), text) == "UNDETERMINED"


def test_correct_closed_block_still_approved(h):
    assert run(h, ai_true(), doc()) == "APPROVED"
    assert h.credit(ALICE) == 7500


def test_exact_unit_close_undetermined_v39(h):
    text = doc().replace("repair_total 8000",
                         "repair_total 8000 WEI.")
    assert run(h, ai_true(), text) == "UNDETERMINED"  # v3.9: no trailing unit inside closed block
    assert h.credit(ALICE) == 0


def test_appeal_correct_still_approved(h):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    assert appeal(h, ai_true(), doc()) == "APPROVED"
    assert h.credit(ALICE) == 7500
