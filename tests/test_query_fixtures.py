from decimal import Decimal

from asfiled.query import Query, answer


KHC = "0001637459"
BHC = "0000885590"
AAPL = "0000320193"


def _q(**kwargs):
    return Query(**kwargs)


def test_khc_fy2017_net_income_look_ahead_day_before_restatement(corpus):
    result = answer(
        corpus,
        _q(
            company="KHC",
            as_of="2019-06-06",
            period_start="2017-01-01",
            period_end="2017-12-30",
            concept="us-gaap:NetIncomeLoss",
        ),
    )
    assert result.outcome == "ok"
    assert result.look_ahead is True
    assert result.as_of is not None
    assert Decimal(result.as_of["value"]) == Decimal("10999000000")
    assert result.as_of["form"] == "10-K"
    assert result.as_of["filed"] == "2018-02-16"
    assert result.as_of["accn"] == "0001637459-18-000015"
    assert Decimal(result.latest["value"]) == Decimal("10941000000")
    # The restated figure must not leak into the as-of value.
    assert Decimal(result.as_of["value"]) != Decimal(result.latest["value"])


def test_khc_fy2017_net_income_no_look_ahead_once_restatement_is_filed(corpus):
    result = answer(
        corpus,
        _q(
            company=KHC,
            as_of="2019-06-07",
            period_start="2017-01-01",
            period_end="2017-12-30",
            concept="NetIncomeLoss",
        ),
    )
    assert result.outcome == "ok"
    assert result.look_ahead is False
    assert Decimal(result.as_of["value"]) == Decimal("10941000000")
    assert result.as_of["filed"] == "2019-06-07"
    assert result.as_of["accn"] == "0001637459-19-000049"
    assert Decimal(result.latest["value"]) == Decimal("10941000000")


def test_khc_fy2017_net_income_missing_before_original_10k(corpus):
    result = answer(
        corpus,
        _q(
            company="KHC",
            as_of="2018-02-15",
            period_start="2017-01-01",
            period_end="2017-12-30",
            concept="us-gaap:NetIncomeLoss",
        ),
    )
    assert result.outcome == "missing"
    assert result.as_of is None
    assert result.look_ahead is False
    assert result.available_in_corpus is True
    assert Decimal(result.latest["value"]) == Decimal("10941000000")


def test_khc_fy2016_net_income_and_fy2017_assets_also_restate(corpus):
    income = answer(
        corpus,
        _q(
            company="KHC",
            as_of="2019-06-06",
            period_start="2016-01-04",
            period_end="2016-12-31",
            concept="us-gaap:NetIncomeLoss",
        ),
    )
    assert income.look_ahead is True
    assert Decimal(income.as_of["value"]) == Decimal("3632000000")
    assert Decimal(income.latest["value"]) == Decimal("3596000000")

    assets = answer(
        corpus,
        _q(
            company="KHC",
            as_of="2019-06-06",
            period_end="2017-12-30",
            concept="us-gaap:Assets",
        ),
    )
    assert assets.look_ahead is True
    assert assets.as_of["period_type"] == "instant"
    assert assets.query["period_start"] is None
    assert Decimal(assets.as_of["value"]) == Decimal("120232000000")
    assert Decimal(assets.latest["value"]) == Decimal("120092000000")


def test_omitted_period_start_selects_longest_duration(corpus):
    result = answer(
        corpus,
        _q(
            company="KHC",
            as_of="2019-06-06",
            period_end="2017-12-30",
            concept="us-gaap:NetIncomeLoss",
        ),
    )
    assert result.outcome == "ok"
    assert result.query["period_start"] == "2017-01-01"
    assert Decimal(result.as_of["value"]) == Decimal("10999000000")
    assert any("longest duration" in note for note in result.notes)


def test_bhc_fy2014_revenues_look_ahead(corpus):
    result = answer(
        corpus,
        _q(
            company="BHC",
            as_of="2016-04-28",
            period_start="2014-01-01",
            period_end="2014-12-31",
            concept="us-gaap:Revenues",
        ),
    )
    assert result.outcome == "ok"
    assert result.look_ahead is True
    assert Decimal(result.as_of["value"]) == Decimal("8263500000")
    assert result.as_of["filed"] == "2015-02-25"
    assert result.as_of["form"] == "10-K"
    assert Decimal(result.latest["value"]) == Decimal("8206000000")
    assert result.latest["filed"] >= "2016-04-29"


def test_bhc_fy2014_revenues_clean_on_amendment_date(corpus):
    result = answer(
        corpus,
        _q(
            company="0000885590",
            as_of="2016-04-29",
            period_start="2014-01-01",
            period_end="2014-12-31",
            concept="Revenues",
        ),
    )
    assert result.outcome == "ok"
    assert result.look_ahead is False
    assert Decimal(result.as_of["value"]) == Decimal("8206000000")
    assert result.as_of["filed"] == "2016-04-29"


def test_aapl_fy2021_revenue_is_stable(corpus):
    result = answer(
        corpus,
        _q(
            company="AAPL",
            as_of="2022-10-01",
            period_start="2020-09-27",
            period_end="2021-09-25",
            concept="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
        ),
    )
    assert result.outcome == "ok"
    assert result.look_ahead is False
    assert Decimal(result.as_of["value"]) == Decimal("365817000000")
    assert Decimal(result.latest["value"]) == Decimal("365817000000")
    assert result.as_of["filed"] == "2021-10-29"
    assert result.as_of["form"] == "10-K"


def test_aapl_fy2021_revenue_missing_the_day_before_the_10k(corpus):
    result = answer(
        corpus,
        _q(
            company="AAPL",
            as_of="2021-10-28",
            period_start="2020-09-27",
            period_end="2021-09-25",
            concept="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
        ),
    )
    assert result.outcome == "missing"
    assert result.as_of is None
    assert result.look_ahead is False
    assert result.available_in_corpus is True
    assert Decimal(result.latest["value"]) == Decimal("365817000000")


def test_aapl_fy2021_becomes_knowable_on_the_filing_date(corpus):
    result = answer(
        corpus,
        _q(
            company="AAPL",
            as_of="2021-10-29",
            period_start="2020-09-27",
            period_end="2021-09-25",
            concept="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
        ),
    )
    assert result.outcome == "ok"
    assert result.look_ahead is False
    assert Decimal(result.as_of["value"]) == Decimal("365817000000")
