"""v3.11 P0 from ChatGPT v3.10 review (9.47/10).

A currency declaration written split in prose, with no digit,
still paid: Invoice currency U.S.D. / in U. S. D. / in U S D
approved against WEI and CREDITS policies, direct and appeal,
before and after the structured blocks, because single-letter
sequences were never rejoined. v3.11 normalizes separated
currency codes before the prose check. Also: real calendar
dates (2027-02-31 was approved) and the technical-acronym
false positive ("Repaired by OEM" was UNDETERMINED).
"""
import pytest
from test_v310_regressions import appeal, h, run  # noqa: F401
from test_v35_regressions import doc

VARIANTS = ["Invoice currency U.S.D.",
            "All amounts denominated in U. S. D.",
            "All amounts denominated in U S D."]


def variant(unit, text, position):
    if position == "after":
        return doc(unit=unit, extra=text)
    return text + " " + doc(unit=unit)


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("position", ["before", "after"])
@pytest.mark.parametrize("text", VARIANTS)
def test_v311_split_currency_direct_undetermined(h, unit, position, text):
    assert run(h, variant(unit, text, position),
               unit=unit) == "UNDETERMINED"
    from test_sureclaim import ALICE
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("position", ["before", "after"])
@pytest.mark.parametrize("text", VARIANTS)
def test_v311_split_currency_appeal_undetermined(h, unit, position, text):
    assert run(h, doc(unit=unit, event="evt-warehouse-999"),
               unit=unit) == "DENIED"
    assert appeal(h, variant(unit, text, position)) == "UNDETERMINED"
    from test_sureclaim import ALICE
    c = h.get_claim()
    assert c["status"] == "APPEAL_UNDETERMINED"
    assert c["payout"] == 0 and h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000
    h.assert_conserved()


def meta(date):
    return doc(extra=("SURECLAIM_META_BEGIN invoice_id INV-2027-701 "
                      "issued_date " + date + " SURECLAIM_META_END"))


@pytest.mark.parametrize("date", ["2027-02-31", "2027-02-29",
                                  "2027-04-31", "2100-02-29"])
def test_v311_nonexistent_calendar_date_undetermined(h, date):
    assert run(h, meta(date)) == "UNDETERMINED"
    from test_sureclaim import ALICE
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("date", ["2028-02-29", "2027-02-28",
                                  "2027-04-30"])
def test_v311_real_calendar_date_approved(h, date):
    assert run(h, meta(date)) == "APPROVED"
    from test_sureclaim import ALICE
    assert h.credit(ALICE) == 7500


@pytest.mark.parametrize("prose", [
    "Repaired by OEM technician with genuine panel.",
    "Replaced LED backlight and tested the LCD panel.",
    "Checked CPU board, GPU connector and USB port.",
])
def test_v311_technical_acronym_prose_approved(h, prose):
    assert run(h, doc(extra=prose)) == "APPROVED"
    from test_sureclaim import ALICE
    assert h.credit(ALICE) == 7500
