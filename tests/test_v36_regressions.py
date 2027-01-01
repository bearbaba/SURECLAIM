"""v3.6 P0: strict structured-document parser.

ChatGPT adversarial review of v3.5 showed the regex parser read
partial tokens and ignored malformed/conflicting fields when a
valid-looking field was also present: repair_total 8000,00 read
as 800, repair_total 8000/2 read as 8000, unit WEI with
repair_total 8000 USD paid, serial_number SN-c1/9 read as SN-c1,
and a second malformed unit:"USD" / repair_total:"6000" was
ignored entirely. A contradiction past the 4000-char excerpt
could likewise be invisible.

v3.6 requires exactly one structured block: each field name
occurs exactly once in the whole document (duplicates reject,
even identical or malformed), fields are contiguous in canonical
order with exact types, no partial token reads, no string-to-
number coercion, the unit trailing repair_total must match the
unit field, and a document whose visible text exceeds the
excerpt bound is inconclusive instead of silently truncated.
Anything ambiguous is UNDETERMINED with the reservation held and
zero payout; a single well-formed wrong identity still DENIED.
"""
import pytest
import stub_genlayer as stub
from test_sureclaim import Harness, gl, ALICE, T0
from test_v35_regressions import ai_true, doc, page, run


@pytest.fixture()
def h():
    return Harness()


# -- partial token reads must not pay (ChatGPT v3.5 P0 cases) -------
@pytest.mark.parametrize("text", [
    doc(total="8000,00"),        # was read as 800, payout 300
    doc(total="8000/2"),         # was read as 8000, payout 7500
    doc(total="8,000"),          # thousands separator
    doc(total="8000.00"),        # decimal
    doc(total="+8000"),          # signed
    doc(total="-8000"),          # negative
    doc(total="8_000"),          # underscore separator
    doc(total="08000"),          # leading zero
    doc(total='"8000"'),         # string, not integer
    doc(serial="SN-c1/9"),       # was read as SN-c1, payout 7500
    doc(event="evt-c1/9"),       # partial event read
    doc(asset="asset-c1:9"),     # partial asset read
])
def test_partial_token_read_undetermined(h, text):
    assert run(h, ai_true(), text) == "UNDETERMINED"


# -- unit trailing the amount must match the unit field -------------
def test_trailing_unit_mismatch_undetermined(h):
    # unit WEI but repair_total 8000 USD: was APPROVED 7500.
    text = doc(extra="").replace("repair_total 8000",
                                 "repair_total 8000 USD")
    assert run(h, ai_true(), text) == "UNDETERMINED"


def test_trailing_unit_match_undetermined_v39(h):
    text = doc().replace("repair_total 8000",
                         "repair_total 8000 WEI")
    assert run(h, ai_true(), text) == "UNDETERMINED"  # v3.9: no trailing unit inside closed block
    assert h.credit(ALICE) == 0


def test_trailing_unit_sentence_period_undetermined_v39(h):
    text = doc().replace("repair_total 8000",
                         "repair_total 8000 WEI.")
    assert run(h, ai_true(), text) == "UNDETERMINED"  # v3.9: no trailing unit inside closed block
    assert h.credit(ALICE) == 0


# -- duplicate keys reject, even identical or malformed -------------
@pytest.mark.parametrize("extra", [
    "unit WEI",                  # identical duplicate
    "event_id evt-c1",           # identical duplicate
    'unit: "USD"',               # malformed duplicate was ignored
    'repair_total: "6000"',      # malformed duplicate was ignored
    "unit=USD",                  # equals-form duplicate
    "repair_total 8000",         # identical duplicate total
])
def test_duplicate_field_undetermined(h, extra):
    assert run(h, ai_true(), doc(extra=extra)) == "UNDETERMINED"


# -- exact syntax/types: no coercion, no alternate separators -------
@pytest.mark.parametrize("text", [
    doc(unit="wei"),             # unit must be canonical uppercase
    doc(unit='"WEI"'),           # quoted unit
    doc(serial='"SN-c1"'),       # quoted serial
    doc().replace("unit WEI", "unit: WEI"),       # colon separator
    doc().replace("unit WEI", "unit=WEI"),        # equals separator
    doc().replace("repair_total 8000", "repair_total: 8000"),
])
def test_noncanonical_syntax_undetermined(h, text):
    assert run(h, ai_true(), text) == "UNDETERMINED"


# -- one contiguous block in canonical order -------------------------
def test_fields_out_of_order_undetermined(h):
    text = ("Repair invoice technician confirms accidental screen "
            "damage. asset_id asset-c1 event_id evt-c1 "
            "serial_number SN-c1 unit WEI repair_total 8000 "
            "Screen replaced, tested working, paid in full.")
    assert run(h, ai_true(), text) == "UNDETERMINED"


def test_fields_separated_by_prose_undetermined(h):
    text = ("Repair invoice technician confirms accidental screen "
            "damage. event_id evt-c1 noted by technician. "
            "asset_id asset-c1 serial_number SN-c1 unit WEI "
            "repair_total 8000 Screen replaced, paid in full.")
    assert run(h, ai_true(), text) == "UNDETERMINED"


def test_json_block_duplicate_keys_undetermined(h):
    text = ("Repair invoice technician confirms accidental screen "
            'damage. {"event_id": "evt-c1", "asset_id": '
            '"asset-c1", "serial_number": "SN-c1", "unit": "WEI", '
            '"unit": "USD", "repair_total": 8000} '
            "Screen replaced, tested working, paid in full.")
    assert run(h, ai_true(), text) == "UNDETERMINED"


# -- excerpt scope: contradiction past the bound is not invisible ---
def test_contradiction_beyond_excerpt_undetermined(h):
    text = doc() + " " + ("filler words here " * 300) + " unit USD"
    assert len(text) > 4000
    assert run(h, ai_true(), text) == "UNDETERMINED"


def test_long_document_without_contradiction_undetermined(h):
    # Scope commitment: visible text over the excerpt bound is
    # inconclusive even when the visible block looks correct,
    # because the contract cannot see the whole document.
    text = doc() + " " + ("technician notes continue " * 200)
    assert len(text) > 4000
    assert run(h, ai_true(), text) == "UNDETERMINED"


# -- controls: strict parser still settles well-formed documents ----
def test_correct_document_still_approved(h):
    assert run(h, ai_true(), doc()) == "APPROVED"
    assert h.credit(ALICE) == 7500


def test_wrong_identity_still_denied(h):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    assert h.credit(ALICE) == 0


def test_dotted_serial_is_different_serial_denied(h):
    # SN-c1.9 is a well-formed but different serial: conclusive
    # denial, never a partial read of SN-c1.
    assert run(h, ai_true(), doc(serial="SN-c1.9")) == "DENIED"
    assert h.credit(ALICE) == 0


# -- appeal path uses the same strict parser -------------------------
def appeal(h, llm, text):
    body, pin, ev_hash = page(text)
    stub.queue_judgement(gl, body, llm)
    h.as_user(ALICE, now=T0 + 200)
    return h.c.appeal("p1", "c1", "https://example.com/appeal-v36",
                      "technician report attached", pin, ev_hash)


@pytest.mark.parametrize("text", [
    doc(total="8000,00"),
    doc(total="8000/2"),
    doc(serial="SN-c1/9"),
    doc(extra='unit: "USD"'),
])
def test_appeal_malformed_document_undetermined(h, text):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    assert appeal(h, ai_true(), text) == "UNDETERMINED"
    c = h.get_claim()
    assert c["status"] == "APPEAL_UNDETERMINED"
    assert c["payout"] == 0 and h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000  # reservation held
    h.assert_conserved()


def test_appeal_correct_document_still_approved(h):
    assert run(h, ai_true(),
               doc(event="evt-warehouse-999")) == "DENIED"
    assert appeal(h, ai_true(), doc()) == "APPROVED"
    assert h.credit(ALICE) == 7500
    h.assert_conserved()
