"""v3.5 P0: identity is verified deterministically from the
evidence document itself, never asserted by the AI.

The document must carry structured fields event_id / asset_id /
serial_number / unit / repair_total. The contract exact-matches
them against the locked claim/policy unit before any LLM call:
a single wrong value is a conclusive DENIED (0 payout) even if
the AI asserts everything true; a missing field or multiple
conflicting values is UNDETERMINED with the reservation held.
The AI schema no longer contains same_event/same_asset/unit at
all: the model only judges coverage/exclusions, evidence
sufficiency and cost reasonableness, and proven_amount is capped
at min(claimed_amount, verified repair_total)."""
import pytest
import stub_genlayer as stub
from test_sureclaim import (Harness, gl, sc, ALICE, T0, INCIDENT)


@pytest.fixture()
def h():
    return Harness()


def ai_true(proven=8000, **kw):
    v = {"covered": True, "coverage": True,
         "evidence_sufficient": True, "proven_amount": proven,
         "reason": "covered, proven, reasonable"}
    v.update(kw)
    return v


def items_block(total):
    # v3.10 itemised block summing exactly to repair_total.
    try:
        t = int(total)
        if str(t) != str(total):
            raise ValueError
    except (TypeError, ValueError):
        t = 8000
    panel = t * 65 // 100
    labour = t * 225 // 1000
    diagnostics = t * 75 // 1000
    tax = t - panel - labour - diagnostics
    return ("SURECLAIM_ITEMS_BEGIN item panel " + str(panel)
            + " item labour " + str(labour)
            + " item diagnostics " + str(diagnostics)
            + " item tax " + str(tax) + " SURECLAIM_ITEMS_END")


def doc(event="evt-c1", asset="asset-c1", serial="SN-c1",
        unit="WEI", total="8000", omit=(), extra=""):
    fields = [("event_id", event), ("asset_id", asset),
              ("serial_number", serial), ("unit", unit),
              ("repair_total", total)]
    body = " ".join(k + " " + v for k, v in fields
                    if k not in omit)
    return ("Repair invoice technician confirms accidental "
            "screen damage from a fall. SURECLAIM_BEGIN " + body
            + " SURECLAIM_END " + items_block(total) + " " + extra
            + " Screen replaced, tested working, paid in full.")


def page(text):
    body = ("<html><body>" + text + "</body></html>").encode()
    pin = " ".join(text.split()[:5])
    ev_hash = sc._evidence_sha256(sc._visible_excerpt(body.decode()))
    return body, pin, ev_hash


def run(h, llm, text):
    body, pin, ev_hash = page(text)
    h.create_scaled()
    h.claim(pin=pin, ev_hash=ev_hash)
    out = h.adjudicate(llm, page=body)
    if out == "UNDETERMINED":
        assert h.credit(ALICE) == 0
        assert h.policy()["reserved"] == 8000  # reservation held
        assert not h.get_claim()["appealed"]  # appeal not consumed
    h.assert_conserved()
    return out


# -- single wrong structured value + AI asserts true => DENIED, 0 --
@pytest.mark.parametrize("text", [
    doc(event="evt-warehouse-999"),          # wrong event_id
    doc(asset="asset-other-999"),            # wrong asset_id
    doc(serial="SN-99"),                     # wrong serial
    doc(unit="USD"),                         # USD invoice, WEI policy
    doc(serial="SN-c10"),                    # substring trap SN-c1
])
def test_wrong_identity_ai_true_denied_zero(h, text):
    assert run(h, ai_true(), text) == "DENIED"
    c = h.get_claim()
    assert c["payout"] == 0 and c["proven_amount"] == 0
    assert h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 0


def test_wrong_event_flags_recorded(h):
    assert run(h, ai_true(), doc(event="evt-warehouse-999")) == "DENIED"
    c = h.get_claim()
    assert c["same_event"] is False and c["same_asset"] is True
    assert c["document_event_id"] == "evt-warehouse-999"
    assert c["event_id"] == "evt-c1"  # locked identity unchanged


# -- missing structured field => UNDETERMINED, reservation held --
@pytest.mark.parametrize("field", [
    "event_id", "asset_id", "serial_number", "unit",
    "repair_total"])
def test_missing_structured_field_undetermined(h, field):
    assert run(h, ai_true(), doc(omit=(field,))) == "UNDETERMINED"


def test_no_structured_fields_at_all_undetermined(h):
    text = ("Repair invoice serial SN-c1 screen replacement "
            "total 8000 WEI paid by owner in full today.")
    assert run(h, ai_true(), text) == "UNDETERMINED"


# -- multiple conflicting values => UNDETERMINED -------------------
@pytest.mark.parametrize("extra", [
    "event_id evt-other-999",       # two event_ids, one correct
    "asset_id asset-other-999",     # two asset_ids
    "serial_number SN-99",          # two serials
    "unit USD",                     # two units
    "repair_total 9000",            # two repair totals
])
def test_conflicting_structured_values_undetermined(h, extra):
    assert run(h, ai_true(), doc(extra=extra)) == "UNDETERMINED"


def test_duplicate_same_value_not_conflicting(h):
    # v3.6 strict parser supersedes this v3.5 expectation:
    # duplicate keys reject even when identical (a malformed
    # second copy was previously ignored entirely).
    out = run(h, ai_true(), doc(extra="event_id evt-c1 unit WEI"))
    assert out == "UNDETERMINED"
    assert h.credit(ALICE) == 0


def test_decimal_repair_total_undetermined(h):
    # repair_total must be an integer; 8000.00 is not silently read
    assert run(h, ai_true(), doc(total="8000.00")) == "UNDETERMINED"


# -- proven_amount capped at verified invoice total ----------------
def test_invoice_6000_ai_claims_8000_capped(h):
    out = run(h, ai_true(proven=8000), doc(total="6000"))
    assert out == "APPROVED"
    c = h.get_claim()
    assert c["verified_invoice_total"] == 6000
    assert c["proven_amount"] == 6000
    assert c["payout"] == 5500 and h.credit(ALICE) == 5500


def test_invoice_6000_ai_claims_7000_capped(h):
    out = run(h, ai_true(proven=7000), doc(total="6000"))
    assert out == "APPROVED"
    assert h.get_claim()["proven_amount"] == 6000
    assert h.credit(ALICE) == 5500


def test_repair_total_zero_no_payout(h):
    assert run(h, ai_true(), doc(total="0")) == "DENIED"
    assert h.credit(ALICE) == 0


def test_correct_document_approved_exact(h):
    assert run(h, ai_true(), doc()) == "APPROVED"
    c = h.get_claim()
    assert c["same_event"] is True and c["same_asset"] is True
    assert c["verified_invoice_total"] == 8000
    assert c["document_unit"] == "WEI"
    assert c["payout"] == 7500 and h.credit(ALICE) == 7500


# -- AI still judges coverage / sufficiency, and only that ---------
def test_ai_exclusion_denies_despite_correct_identity(h):
    llm = ai_true(proven=0, covered=False, coverage=False)
    assert run(h, llm, doc()) == "DENIED"
    assert h.credit(ALICE) == 0


def test_ai_evidence_insufficient_denies(h):
    llm = ai_true(proven=0, covered=False,
                  evidence_sufficient=False)
    assert run(h, llm, doc()) == "DENIED"
    assert h.credit(ALICE) == 0


def test_ai_identity_assertion_is_extra_key_undetermined(h):
    # The model may not assert identity: same_event is not in the
    # v3.5 verdict schema, so returning it is a schema failure.
    llm = ai_true()
    llm["same_event"] = True
    llm["same_asset"] = True
    llm["unit"] = "WEI"
    assert run(h, llm, doc()) == "UNDETERMINED"


def test_prompt_has_no_identity_schema(h):
    assert run(h, ai_true(), doc()) == "APPROVED"
    prompt = gl.nondet.llm_prompts[-1]
    assert '"same_event"' not in prompt
    assert '"same_asset"' not in prompt
    assert "repair_total" in prompt
    assert "evidence_sufficient" in prompt


# -- appeal ---------------------------------------------------------
def appeal(h, llm, text, note="technician report attached"):
    body, pin, ev_hash = page(text)
    stub.queue_judgement(gl, body, llm)
    h.as_user(ALICE, now=T0 + 200)
    return h.c.appeal("p1", "c1", "https://example.com/appeal-v35",
                      note, pin, ev_hash)


def test_appeal_correct_document_approved(h):
    # Initial evidence is for the wrong event: conclusive denial.
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    assert appeal(h, ai_true(), doc()) == "APPROVED"
    c = h.get_claim()
    assert c["payout"] == 7500 and h.credit(ALICE) == 7500
    assert c["original_incident"] == INCIDENT
    assert c["event_id"] == "evt-c1"
    h.assert_conserved()


def test_appeal_note_does_not_overwrite_original(h):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    note = ("event_id evt-hacked-999 asset_id asset-hacked "
            "serial_number HACK-999 unit USD repair_total 99999")
    # Correct appeal document; the note's fake identity is inert.
    assert appeal(h, ai_true(), doc(), note=note) == "APPROVED"
    c = h.get_claim()
    assert c["incident"] == INCIDENT
    assert c["original_incident"] == INCIDENT
    assert c["event_id"] == "evt-c1"
    assert c["asset_id"] == "asset-c1"
    assert c["serial_number"] == "SN-c1"
    assert c["unit"] == "WEI"
    assert c["appeal_note"] == note
    assert c["payout"] == 7500  # note cannot inflate the amount


def test_appeal_note_cannot_rescue_wrong_document(h):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    note = "event_id evt-c1 asset_id asset-c1 serial_number SN-c1"
    out = appeal(h, ai_true(), doc(serial="SN-99"), note=note)
    assert out == "DENIED"
    assert h.credit(ALICE) == 0
    assert h.get_claim()["serial_number"] == "SN-c1"
