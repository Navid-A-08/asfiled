from datetime import date
from decimal import Decimal

import pytest

from asfiled.protocol import (
    CONTRACT_VERSION,
    accession_sort_key,
    decimal_value,
    normalize_cik,
    parse_concept,
    values_differ,
)
from asfiled.protocol import Fact


def test_contract_version():
    assert CONTRACT_VERSION == "1.0"


def test_normalize_cik():
    assert normalize_cik("1637459") == "0001637459"
    assert normalize_cik("0000320193") == "0000320193"
    assert normalize_cik(885590) == "0000885590"


def test_parse_concept_defaults_to_us_gaap():
    assert parse_concept("NetIncomeLoss") == ("us-gaap", "NetIncomeLoss")
    assert parse_concept("us-gaap:Assets") == ("us-gaap", "Assets")


def test_decimal_is_exact_and_rejects_floats():
    assert decimal_value("10999000000") == Decimal("10999000000")
    assert decimal_value(10941000000) == Decimal("10941000000")
    with pytest.raises(TypeError):
        decimal_value(10941000000.0)


def test_later_accession_uses_year_and_sequence_not_prefix():
    earlier = accession_sort_key("0000885590-15-000015")
    later = accession_sort_key("0000885590-16-000101")
    assert later > earlier
    # A later sequence from a third-party prefix still compares on year+seq.
    agent = accession_sort_key("0001047469-16-000200")
    issuer = accession_sort_key("0000885590-16-000100")
    assert agent > issuer


def test_values_differ_uses_exact_decimal_and_unit():
    base = dict(
        cik="0001637459",
        taxonomy="us-gaap",
        concept="NetIncomeLoss",
        accn="0001637459-18-000015",
        form="10-K",
        filed=date(2018, 2, 16),
        period_end=date(2017, 12, 30),
        period_start=date(2017, 1, 1),
        fy=2017,
        fp="FY",
        entity_name="Kraft Heinz Co",
    )
    left = Fact(unit="USD", value=Decimal("10999000000"), **base)
    right = Fact(unit="USD", value=Decimal("10941000000"), **base)
    same = Fact(unit="USD", value=Decimal("10999000000"), **base)
    unit = Fact(unit="EUR", value=Decimal("10999000000"), **base)
    assert values_differ(left, right)
    assert not values_differ(left, same)
    assert values_differ(left, unit)
