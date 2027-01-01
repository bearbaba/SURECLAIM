"""v3.12 P0 from ChatGPT v3.11 review (9.49/10).

The split-currency check rejoined a whole run of single
letters and compared only the full joined form, so a natural
next sentence starting with a single letter hid the code:
"Invoice currency U.S.D. A technician inspected the device."
joined to USDA and "I confirm the repair." joined to USDI,
both APPROVED direct and appeal, both units, before and after
the structured blocks (48/48). v3.12 checks every contiguous
substring of a separated-letter run, so a single letter before
or after cannot hide a currency code or word. Also the AC/IT
technical-acronym false positives.
"""
import pytest
from test_v310_regressions import appeal, h, run  # noqa: F401
from test_v35_regressions import doc

VARIANTS = ["Invoice currency U.S.D.",
            "All amounts denominated in U. S. D.",
            "All amounts denominated in U S D."]
NEXT = ["A technician inspected the device.",
        "I confirm the repair."]


def variant(unit, text, position):
    if position == "after":
        return doc(unit=unit, extra=text)
    return text + " " + doc(unit=unit)


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("position", ["before", "after"])
@pytest.mark.parametrize("nxt", NEXT)
@pytest.mark.parametrize("text", VARIANTS)
def test_v312_split_currency_next_sentence_direct(h, unit, position,
                                                  nxt, text):
    assert run(h, variant(unit, text + " " + nxt, position),
               unit=unit) == "UNDETERMINED"
    from test_sureclaim import ALICE
    assert h.credit(ALICE) == 0


@pytest.mark.parametrize("unit", ["WEI", "CREDITS"])
@pytest.mark.parametrize("position", ["before", "after"])
@pytest.mark.parametrize("nxt", NEXT)
@pytest.mark.parametrize("text", VARIANTS)
def test_v312_split_currency_next_sentence_appeal(h, unit, position,
                                                  nxt, text):
    assert run(h, doc(unit=unit, event="evt-warehouse-999"),
               unit=unit) == "DENIED"
    assert appeal(h, variant(unit, text + " " + nxt,
                             position)) == "UNDETERMINED"
    from test_sureclaim import ALICE
    c = h.get_claim()
    assert c["status"] == "APPEAL_UNDETERMINED"
    assert c["payout"] == 0 and h.credit(ALICE) == 0
    assert h.policy()["reserved"] == 8000
    h.assert_conserved()


@pytest.mark.parametrize("prose", [
    "Replaced the AC adapter and tested charging.",
    "Repaired by the IT department technician.",
    "A technician inspected the device and confirmed damage.",
    "I confirm the repair was completed and tested.",
])
def test_v312_technical_prose_approved(h, prose):
    assert run(h, doc(extra=prose)) == "APPROVED"
    from test_sureclaim import ALICE
    assert h.credit(ALICE) == 7500
