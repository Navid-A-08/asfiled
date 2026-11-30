from decimal import Decimal

from asfiled.query import Query, answer


def test_same_date_conflict_uses_later_accession(corpus_with_constructed):
    result = answer(
        corpus_with_constructed,
        Query(
            company="0009999999",
            as_of="2020-03-15",
            period_start="2019-01-01",
            period_end="2019-12-31",
            concept="us-gaap:Revenues",
        ),
    )
    assert result.outcome == "conflict"
    assert result.same_date_conflict is True
    assert result.look_ahead is False  # later 2021 filing keeps 1,500,000
    assert Decimal(result.as_of["value"]) == Decimal("1500000")
    assert result.as_of["accn"] == "0009999999-20-000020"
    assert result.as_of["form"] == "10-K/A"
    assert len(result.contenders) == 2
    values = {Decimal(item["value"]) for item in result.contenders}
    assert values == {Decimal("1000000"), Decimal("1500000")}


def test_same_date_conflict_does_not_hide_the_losing_value(corpus_with_constructed):
    result = answer(
        corpus_with_constructed,
        Query(
            company="0009999999",
            as_of="2020-03-15",
            period_start="2019-01-01",
            period_end="2019-12-31",
            concept="Revenues",
        ),
    )
    losing = next(item for item in result.contenders if item["accn"] == "0009999999-20-000010")
    assert Decimal(losing["value"]) == Decimal("1000000")
    assert losing["form"] == "10-K"


def test_constructed_example_is_not_in_the_demo_universe(corpus):
    result = answer(
        corpus,
        Query(
            company="0009999999",
            as_of="2020-03-15",
            period_start="2019-01-01",
            period_end="2019-12-31",
            concept="us-gaap:Revenues",
        ),
    )
    assert result.outcome == "missing"
    assert result.available_in_corpus is False
