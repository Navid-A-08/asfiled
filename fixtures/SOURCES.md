# Fixture sources

The demo and the default test suite run entirely offline from the JSON files
in this directory. They do not call the SEC, or any other host, at runtime.

## Real excerpts

The company files under `companies/` are trimmed excerpts of the
[SEC EDGAR Company Facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces):

| CIK | Entity name (as reported by the API) | Source URL | Retrieved |
| --- | --- | --- | --- |
| 0001637459 | Kraft Heinz Co | https://data.sec.gov/api/xbrl/companyfacts/CIK0001637459.json | 2026-11-30 |
| 0000885590 | Bausch Health Companies Inc. | https://data.sec.gov/api/xbrl/companyfacts/CIK0000885590.json | 2026-11-30 |
| 0000320193 | Apple Inc. | https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json | 2026-11-30 |

Each excerpt keeps a small set of `us-gaap` concepts (revenue-like tags,
`NetIncomeLoss` or `ProfitLoss`, and `Assets`) and a limited window of
period-end dates. Field names follow the company-facts JSON: `val` is stored
here as `value` (decimal string), with `start`, `end`, `accn`, `form`,
`filed`, `fy`, and `fp`.

These excerpts are U.S. government work from the Securities and Exchange
Commission. Works of the United States government are not subject to
copyright in the United States (17 U.S.C. § 105). This project is not
affiliated with or endorsed by the SEC. The fixture values are as-reported
XBRL company facts; they are not a vendor-standardized fundamentals product
and they are not a substitute for Compustat or any other commercial database.

Filings used in the worked examples can be read on EDGAR by accession number,
for example:

- Kraft Heinz FY 2017 Form 10-K, filed 2018-02-16, accession `0001637459-18-000015`
- Kraft Heinz FY 2018 Form 10-K, filed 2019-06-07, accession `0001637459-19-000049`
- Bausch Health (then Valeant) FY 2014 Form 10-K, filed 2015-02-25, accession `0000885590-15-000015`
- Bausch Health FY 2015 Form 10-K, filed 2016-04-29, accession `0000885590-16-000101`
- Apple FY 2021 Form 10-K, filed 2021-10-29, accession `0000320193-21-000105`

## Constructed fixture

`constructed/same-date-conflict.json` is synthetic. It exists only so the
test suite can exercise the same-filed-date tie-break rule. It is clearly
labeled and is not loaded into the default demo universe.

## Tickers

Tickers in `universe.json` are frozen aliases for the CIKs in this repository.
They are not resolved live from a ticker service.
