"""v3.10 P0s from ChatGPT v3.9 review.

Prose outside the closed block still paid when it carried a
conflicting amount or currency in forms the blacklist missed:
Final amount 8000-7000 / 8000 <unicode minus> 7000 /
8000 less 7000 / Final amount 1000, and Total due 8000ISK /
8000 U.S.D. / 8000<peso sign> / 8000<d with stroke>.

v3.10 format: identity block + required itemised block whose
item amounts sum exactly to repair_total + optional metadata
block (invoice_id / issued_date in deterministic formats).
Prose outside every structured block carries no digits, no
financial symbols and no cardinal number words at all.
Anything outside the supported format is UNDETERMINED, zero
payout, reservation held, direct and appeal, both units,
even when the AI asserts approval.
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
    return h.c.appeal("p1", "c1", "https://example.com/appeal-v310",
                      "technician report attached", pin, ev_hash)


def variant(unit, kind):
    extras = {
        "hyphen_expr": "Final amount 8000-7000.",
        "unicode_minus": "Final amount 8000 \u2212 7000.",
        "less_expr": "Final amount 8000 less 7000.",
        "final_1000": "Final amount 1000.",
        "isk_joined": "Total due 8000ISK.",
        "usd_dotted": "Invoice total 8000 U.S.D.",
        "peso_sign": "Total due 8000\u20b1.",
        "dong_letter": "Total due 8000\u0111.",
    }
    return doc(unit=unit, extra=extras[kind])


KINDS = ["hyphen_expr", "unicode_minus", "less_expr", "final_1000",
         "isk_joined", "usd_dotted", "peso_sign", "dong_letter"]


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("kind", KINDS)
def test_v310_direct_undetermined(h, unit, kind):
    assert run(h, variant(unit, kind), unit=unit) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("kind", KINDS)
def test_v310_appeal_undetermined(h, unit, kind):
    assert run(h, doc(unit=unit, event="evt-warehouse-999"),
               unit=unit) == "DENIED"
    assert appeal(h, variant(unit, kind)) == "UNDETERMINED"
    c = h.get_claim()
    assert c["status"] == "APPEAL_UNDETERMINED"
    assert c["payout"] == 0 and h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000
    h.assert_conserved()


# -- itemised structured block: sum must equal repair_total --
def test_v310_itemised_sum_mismatch_undetermined(h):
    text = doc().replace("item tax 400", "item tax 300")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def test_v310_missing_items_block_undetermined(h):
    text = doc()
    start = text.index("SURECLAIM_ITEMS_BEGIN")
    end = text.index("SURECLAIM_ITEMS_END") + len("SURECLAIM_ITEMS_END")
    assert run(h, text[:start] + text[end:]) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def test_v310_duplicate_item_label_undetermined(h):
    text = doc().replace("item labour 1800", "item panel 1800")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def test_v310_item_amount_expression_undetermined(h):
    text = doc().replace("item panel 5200", "item panel 5200-200")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


# -- metadata block: deterministic formats only --
def test_v310_metadata_block_approved(h):
    text = doc(extra=("SURECLAIM_META_BEGIN invoice_id INV-2027-701 "
                      "issued_date 2027-01-01 SURECLAIM_META_END"))
    assert run(h, text) == "APPROVED"
    assert h.credit(ALICE) == 7500


def test_v310_metadata_malformed_date_undetermined(h):
    text = doc(extra=("SURECLAIM_META_BEGIN invoice_id INV-2027-701 "
                      "issued_date 2027-13-40 SURECLAIM_META_END"))
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def test_v310_metadata_amount_smuggled_undetermined(h):
    text = doc(extra=("SURECLAIM_META_BEGIN invoice_id INV-2027-701 "
                      "issued_date 2027-01-01 total 1000 "
                      "SURECLAIM_META_END"))
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


# -- prose: no digits, no financial symbols, no number words --
def test_v310_prose_cardinal_words_undetermined(h):
    text = doc(extra="Final amount eight thousand less seven thousand.")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def test_v310_prose_bare_number_undetermined(h):
    text = doc(extra="Technician visited the workshop twice 2 times.")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
def test_v310_correct_itemised_approved(h, unit):
    assert run(h, doc(unit=unit), unit=unit) == "APPROVED"
    assert h.credit(ALICE) == 7500


def test_v310_prose_currency_code_word_undetermined(h):
    text = doc(extra="Technician was paid in ISK by the owner.")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def test_v310_prose_roman_amount_undetermined(h):
    text = doc(extra="Final amount VIII thousand in total.")
    assert run(h, text) == "UNDETERMINED"
    assert h.credit(ALICE) == 0
