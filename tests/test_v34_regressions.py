"""v3.4 P0: verdict schema is mandatory and exact. Missing/null/
mistyped same_event, same_asset, coverage, evidence_sufficient,
proven_amount or unit => UNDETERMINED, never inferred from serial
substring, never defaulted to the locked unit, never derived from
a model-declared percent. Identity tokens present only as a
substring of a longer token (SN-c1 inside SN-c10) are a mismatch."""
import pytest
import stub_genlayer as stub
from test_sureclaim import (Harness, verdict, gl, sc, ALICE, T0)


@pytest.fixture()
def h():
    return Harness()


def page(text):
    body = ("<html><body>" + text + "</body></html>").encode()
    pin = " ".join(text.split()[:5])
    ev_hash = sc._evidence_sha256(sc._visible_excerpt(body.decode()))
    return body, pin, ev_hash


SERIAL_PAGE = ("Repair invoice serial SN-c1 screen replacement "
               "total 8000 WEI paid by owner.")
USD_PAGE = ("Repair invoice serial SN-c1 screen replacement "
            "total 8000 USD paid by owner.")
SUBSTRING_PAGE = ("Repair invoice serial SN-c10 screen replacement "
                  "total 8000 WEI paid by owner.")


def run(h, llm, text=SERIAL_PAGE):
    body, pin, ev_hash = page(text)
    h.create_scaled()
    h.claim(pin=pin, ev_hash=ev_hash)
    out = h.adjudicate(llm, page=body)
    assert h.credit(ALICE) == (5500 if out == "APPROVED" else 0)
    if out == "UNDETERMINED":
        assert h.policy()["reserved"] == 8000
    h.assert_conserved()
    return out


def full(**kw):
    v = verdict(True, 75)
    v.update(kw)
    return v


# 1: minimal old-prompt response must not pay
def test_minimal_schema_undetermined(h):
    llm = {"covered": True, "proven_percent": 75, "reason": "ok"}
    assert run(h, llm) == "UNDETERMINED"


# 2-8: each mandatory field missing/null => UNDETERMINED
@pytest.mark.parametrize("field", [
    "same_event", "same_asset", "coverage", "evidence_sufficient",
    "proven_amount", "unit", "covered", "reason"])
def test_missing_field_undetermined(h, field):
    v = full()
    del v[field]
    assert run(h, v) == "UNDETERMINED"


@pytest.mark.parametrize("field", [
    "same_event", "same_asset", "coverage", "evidence_sufficient",
    "proven_amount", "unit"])
def test_null_field_undetermined(h, field):
    assert run(h, full(**{field: None})) == "UNDETERMINED"


# 9: USD invoice, unit omitted -> not defaulted to locked WEI
def test_usd_invoice_missing_unit_undetermined(h):
    v = full()
    del v["unit"]
    assert run(h, v, USD_PAGE) == "UNDETERMINED"


# 10: serial only as substring of SN-c10, minimal schema
def test_serial_substring_minimal_undetermined(h):
    llm = {"covered": True, "proven_percent": 75, "reason": "ok"}
    assert run(h, llm, SUBSTRING_PAGE) == "UNDETERMINED"


# 11: serial substring even with full schema asserting same_asset
def test_serial_substring_full_schema_no_payout(h):
    assert run(h, full(), SUBSTRING_PAGE) in ("DENIED", "UNDETERMINED")


# 12: extra key rejected (exact schema)
def test_extra_key_undetermined(h):
    assert run(h, full(payout=99999)) == "UNDETERMINED"


# 13: mistyped proven_amount (string) rejected, no coercion
def test_string_proven_amount_undetermined(h):
    assert run(h, full(proven_amount="6000")) == "UNDETERMINED"


# 14: mistyped boolean rejected
def test_string_boolean_undetermined(h):
    assert run(h, full(same_event="true")) == "UNDETERMINED"


# 15: inconsistent coverage vs covered => UNDETERMINED
def test_inconsistent_coverage_undetermined(h):
    assert run(h, full(coverage=False)) == "UNDETERMINED"


# 16: wrong event / asset conclusive denial, no payout
def test_wrong_event_denied(h):
    assert run(h, full(covered=False, same_event=False,
                       proven_amount=0)) == "DENIED"


def test_wrong_asset_denied(h):
    assert run(h, full(covered=False, same_asset=False,
                       proven_amount=0)) == "DENIED"


# 17: explicit wrong unit => UNDETERMINED, reservation held
def test_wrong_unit_undetermined(h):
    assert run(h, full(unit="USD"), USD_PAGE) == "UNDETERMINED"


# 18: correct full schema approves exact amount-derived payout
def test_correct_full_schema_approved(h):
    assert run(h, full()) == "APPROVED"
    c = h.get_claim()
    assert c["proven_amount"] == 6000 and c["payout"] == 5500


# 19: prompt itself must demand the full schema
def test_prompt_demands_full_schema(h):
    run(h, full())
    prompt = gl.nondet.llm_prompts[-1]
    for field in ("same_event", "same_asset", "coverage",
                  "evidence_sufficient", "proven_amount", "unit"):
        assert field in prompt
