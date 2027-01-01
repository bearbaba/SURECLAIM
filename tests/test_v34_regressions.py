"""v3.4 P0: verdict schema is mandatory and exact. Missing/null/
mistyped coverage, evidence_sufficient or proven_amount =>
UNDETERMINED, never inferred from serial substring, never
defaulted to the locked unit, never derived from a model-declared
percent. (v3.5 removed same_event/same_asset/unit from the AI
schema entirely; identity/unit now come from the structured
document, so those cases below use structured pages with the
same zero-payout assertions.)"""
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


SERIAL_PAGE = ("Repair invoice technician confirms accidental "
               "screen damage. SURECLAIM_BEGIN event_id evt-c1 "
               "asset_id asset-c1 serial_number SN-c1 unit WEI "
               "repair_total 8000 SURECLAIM_END "
               "SURECLAIM_ITEMS_BEGIN item panel 5200 item labour "
               "1800 item diagnostics 600 item tax 400 "
               "SURECLAIM_ITEMS_END screen replaced and tested "
               "working.")
USD_PAGE = ("Repair invoice technician confirms accidental "
            "screen damage. SURECLAIM_BEGIN event_id evt-c1 "
            "asset_id asset-c1 serial_number SN-c1 unit USD "
            "repair_total 8000 SURECLAIM_END "
            "SURECLAIM_ITEMS_BEGIN item panel 5200 item labour "
            "1800 item diagnostics 600 item tax 400 "
            "SURECLAIM_ITEMS_END screen replaced and tested "
            "working.")
WRONG_EVENT_PAGE = SERIAL_PAGE.replace("evt-c1", "evt-other-999")
WRONG_ASSET_PAGE = SERIAL_PAGE.replace("asset-c1", "asset-other")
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
    "coverage", "evidence_sufficient", "proven_amount",
    "covered", "reason"])
def test_missing_field_undetermined(h, field):
    v = full()
    del v[field]
    assert run(h, v) == "UNDETERMINED"


@pytest.mark.parametrize("field", [
    "coverage", "evidence_sufficient", "proven_amount",
    "covered", "reason"])
def test_null_field_undetermined(h, field):
    assert run(h, full(**{field: None})) == "UNDETERMINED"


# 9: USD document -> unit comes from the document, never
# defaulted to the locked WEI; conclusive denial, zero payout
def test_usd_document_denied_not_defaulted(h):
    assert run(h, full(), USD_PAGE) == "DENIED"


# 10: serial only as substring of SN-c10, minimal schema
def test_serial_substring_minimal_undetermined(h):
    llm = {"covered": True, "proven_percent": 75, "reason": "ok"}
    assert run(h, llm, SUBSTRING_PAGE) == "UNDETERMINED"


# 11: serial only as substring, no structured fields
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
    assert run(h, full(coverage="true")) == "UNDETERMINED"


# 15: inconsistent coverage vs covered => UNDETERMINED
def test_inconsistent_coverage_undetermined(h):
    assert run(h, full(coverage=False)) == "UNDETERMINED"


# 16: wrong event / asset conclusive denial, no payout
def test_wrong_event_denied(h):
    assert run(h, full(), WRONG_EVENT_PAGE) == "DENIED"


def test_wrong_asset_denied(h):
    assert run(h, full(), WRONG_ASSET_PAGE) == "DENIED"


# 17: explicit wrong document unit => DENIED, zero payout
def test_wrong_unit_denied(h):
    assert run(h, full(), USD_PAGE) == "DENIED"


# 18: correct full schema approves exact amount-derived payout
def test_correct_full_schema_approved(h):
    assert run(h, full()) == "APPROVED"
    c = h.get_claim()
    assert c["proven_amount"] == 6000 and c["payout"] == 5500


# 19: prompt itself must demand the full schema
def test_prompt_demands_full_schema(h):
    run(h, full())
    prompt = gl.nondet.llm_prompts[-1]
    for field in ("coverage", "evidence_sufficient",
                  "proven_amount", "repair_total"):
        assert field in prompt
    assert '"same_event"' not in prompt
