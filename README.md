# AsFiled

A point-in-time **as-of** query for as-reported SEC company facts.

Financial research often treats the latest restated revenue, income, or
assets as if those figures had been known on the original filing date.
Amendments and restatements arrive later. Using them in the past leaks
future knowledge into the record.

AsFiled answers a narrower official question. Given an as-of date *T*, a
company, a fiscal period, and an accounting concept, it returns:

- **as_of** — the fact value from the latest filing in the corpus whose
  accepted/filed date is on or before *T*, with accession, form, and filed
  date
- **latest** — the value using every filing in the corpus, including those
  after *T*
- **look_ahead** — true if and only if those two values differ (exact
  `Decimal` comparison)
- **outcome** — `ok`, `missing`, `conflict`, or `ambiguous`

A restatement filed after *T* cannot appear as the value knowable at *T*.
If no filing on or before *T* reports the concept for that period, the
as-of value is missing. The protocol never invents a number.

This is not a trading strategy, a forecast, or a Compustat replacement. It
is a small deterministic protocol over as-reported SEC EDGAR company facts,
plus a local demo. The contract in [`contract/asfiled-query-v1.md`](contract/asfiled-query-v1.md)
is the source of truth (version 1.0).

<p align="center">
  <img src="screenshots/lookahead-khc-fy2017.png" width="560" alt="AsFiled demo: Kraft Heinz FY2017 net income as of 6 June 2019, flagged as look-ahead because the restated figure was filed the next day">
</p>
<p align="center"><sub>Kraft Heinz FY 2017 as of 6 June 2019: the restatement filed the next day is flagged as <b>look-ahead</b>, not passed off as knowable.</sub></p>

## Install and run the demo

The demo and the default test suite run **offline** from the fixtures in
this repository. They do not call the SEC at runtime.

Python 3.11 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m asfiled serve
```

Then open [http://127.0.0.1:8770/](http://127.0.0.1:8770/). The server
binds to loopback only. `asfiled serve` is also available as a console
script after the editable install.

To run one official query as JSON:

```bash
python -m asfiled query \
  --company KHC \
  --as-of 2019-06-06 \
  --period-start 2017-01-01 \
  --period-end 2017-12-30 \
  --concept us-gaap:NetIncomeLoss
```

```bash
pytest
```

## What the fixtures show

The frozen universe is a trimmed excerpt of the SEC Company Facts API for
three issuers. Tickers are fixture aliases for CIKs, not a live lookup.

### The Kraft Heinz Company (KHC, CIK 0001637459)

In its FY 2017 Form 10-K, filed 16 February 2018 (accession
`0001637459-18-000015`), Kraft Heinz reported **net income of
$10,999,000,000** for the fiscal year ended 30 December 2017
(`us-gaap:NetIncomeLoss`).

On 7 June 2019 it filed its FY 2018 Form 10-K (accession
`0001637459-19-000049`), which restated that prior-year figure to
**$10,941,000,000**.

| As-of date | Knowable net income | Look-ahead? |
| --- | ---: | --- |
| 15 February 2018 | missing (the original 10-K is not filed yet) | no |
| 6 June 2019 | $10,999,000,000, from the 16 Feb 2018 10-K | **yes** — latest in the corpus is $10,941,000,000 |
| 7 June 2019 | $10,941,000,000, from the FY 2018 10-K | no |

The same 7 June 2019 filing also restated FY 2016 net income from
$3,632,000,000 to $3,596,000,000, and total assets at 30 December 2017
from $120,232,000,000 to $120,092,000,000.

Net sales for those years moved onto a later revenue taxonomy tag
(`us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax`) and are
**not** silently merged with the earlier `us-gaap:SalesRevenueGoodsNet`
facts. AsFiled queries one concept at a time.

### Bausch Health Companies Inc. (BHC, CIK 0000885590)

Then Valeant Pharmaceuticals. For calendar 2014,
`us-gaap:Revenues` was **$8,263,500,000** in the Form 10-K filed
25 February 2015 (accession `0000885590-15-000015`). The FY 2015 Form 10-K,
filed 29 April 2016 (accession `0000885590-16-000101`), reports
**$8,206,000,000** for the same period.

As of 28 April 2016, the knowable value is still $8,263,500,000, and
look-ahead is true.

### Apple Inc. (AAPL, CIK 0000320193)

A stable case. FY 2021 revenue under
`us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, for the
fiscal year ended 25 September 2021, is **$365,817,000,000** in the Form
10-K filed 29 October 2021 and is unchanged in later 10-K comparables in
this corpus.

| As-of date | Knowable FY 2021 revenue | Look-ahead? |
| --- | ---: | --- |
| 28 October 2021 | missing | no |
| 1 October 2022 | $365,817,000,000 | no |

## Protocol notes in brief

- **Filed date is inclusive.** A filing accepted on *T* is knowable at *T*.
- **Periods.** Duration concepts (income and revenue) have a start and an
  end. Instant concepts (assets) have only an end. If `period_start` is
  omitted for a duration concept, AsFiled selects the unique longest
  duration ending on *P*, typically the fiscal year.
- **Units.** Values are exact decimals. The default unit is `USD` when
  present. There is no currency conversion.
- **Same-date tie-break.** If two filings on the same date disagree, the
  later accession wins (year and sequence of the accession number), the
  outcome is `conflict`, and the other facts are returned as contenders.
  The disagreement is never hidden.
- **Taxonomy tags are not standardized items.** A later restatement filed
  under a different `us-gaap` concept will not appear as a revision of the
  earlier concept.

See [`contract/asfiled-query-v1.md`](contract/asfiled-query-v1.md) for the
full rules.

## Data attribution

The company fixtures under `fixtures/companies/` are trimmed excerpts of
the [SEC EDGAR Company Facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces),
retrieved 30 November 2026. Source URLs and the period-end windows are
recorded in [`fixtures/SOURCES.md`](fixtures/SOURCES.md).

This is U.S. government work and is not subject to copyright in the United
States (17 U.S.C. § 105). AsFiled is not affiliated with or endorsed by
the Securities and Exchange Commission. The figures are as-reported XBRL
company facts, not a vendor-standardized fundamentals product.

`fixtures/constructed/same-date-conflict.json` is synthetic and is used
only by the test suite.

## Screenshots

`screenshots/` shows the local demo: the landing page, a Kraft Heinz look-ahead case, a stable Apple case, and an Apple period that is not yet filed at T.

## License

MIT License. Copyright © 2026 Navid Abdollahzadeh.

The bundled IBM Plex fonts are Copyright © IBM Corp. and are licensed
under the SIL Open Font License, Version 1.1 (see
`src/asfiled/static/fonts/OFL.txt`).
