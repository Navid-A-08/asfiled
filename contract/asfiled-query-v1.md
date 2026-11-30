# AsFiled official query, contract v1.0

AsFiled answers a single official question:

> As of date **T**, for this **company**, **fiscal period**, and **accounting
> concept**, what fact value was knowable from filings in the corpus whose
> accepted/filed date is on or before T? What is the latest value in the
> corpus, including filings after T? Do those two values differ?

The protocol never invents a number. It never silently returns a later
restatement, amendment, or recast as the as-of value.

This is an as-reported SEC company-facts protocol. It is not a
Compustat replacement, a trading strategy, a forecast, or a fraud model.
It does not map taxonomy tags into a vendor-style standardized item.
If a company reports "revenue" under `us-gaap:SalesRevenueGoodsNet` in one
year and under `us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax`
in a later filing, those are different concepts and are queried separately.

## Query

| Field | Required | Meaning |
| --- | --- | --- |
| `company` | yes | A 10-digit CIK, an unpadded CIK, or a ticker alias listed in the fixture universe. Tickers are frozen aliases, not a live lookup. |
| `as_of` | yes | Inclusive as-of date T (`YYYY-MM-DD`). A filing filed on T is knowable at T. |
| `period_end` | yes | Fiscal period end date P (`YYYY-MM-DD`). |
| `concept` | yes | An accounting concept, written as `taxonomy:LocalName` or as `LocalName` (the default taxonomy is `us-gaap`). Examples: `us-gaap:NetIncomeLoss`, `us-gaap:Assets`, `us-gaap:Revenues`, `us-gaap:SalesRevenueNet`. |
| `period_start` | no | Duration start date S. See [Periods](#periods). |
| `unit` | no | Unit of the fact, for example `USD`. See [Units](#units). |

The v1 corpus is a frozen set of as-reported facts, each with a filing
`form`, accession (or fixture filing id), and `filed` date. Forms that
appear in the fixture — commonly `10-K`, `10-K/A`, `10-Q`, `10-Q/A`, and
sometimes `8-K` or `10-QT` — are all eligible. The protocol does not
silently drop a form type.

## Response

A query always returns the contract version and the following fields.

### `as_of`

The fact selected from filings with `filed <= T`, or `null` if no such
fact exists. The selected fact includes:

- `value` — decimal string, exact
- `unit`
- `accn` — EDGAR accession number, or a fixture filing id
- `form`
- `filed`
- `period_start` (null for instant facts)
- `period_end`
- `period_type` — `duration` or `instant`
- `concept`, `taxonomy`
- `fy` and `fp` when the source fact has them

### `latest`

The fact selected from **all** filings in the corpus for the same company,
concept, period, and unit, including those filed after T. `null` only when
the corpus has no matching fact at all.

### `look_ahead`

`true` if and only if both `as_of` and `latest` are present and they differ
under the numeric rule below. If either side is missing, `look_ahead` is
`false`.

### `outcome`

One of:

| Outcome | Meaning |
| --- | --- |
| `ok` | A value was knowable at T. The winning filed date does not contain disagreeing values. |
| `missing` | No value was knowable at T. `as_of` is `null`. This includes both "the period has not been filed yet as of T" and "the corpus has no fact for this period." Those two cases are distinguished by whether `latest` is present, and by `available_in_corpus`. |
| `conflict` | A value was knowable at T, but two or more facts filed on the winning as-of date disagree in value or unit. A winner is still selected by the [tie-break](#same-date-tie-break). The disagreeing facts are listed in `contenders`. The conflict is never hidden. |
| `ambiguous` | The query did not uniquely identify a period or unit. No fact is selected. The `notes` field explains what to supply. |

### Other fields

- `contract_version`: `"1.0"`
- `available_in_corpus`: `true` iff at least one matching fact exists in the corpus (i.e., `latest` is not null)
- `same_date_conflict`: `true` iff `outcome` is `conflict`
- `contenders`: the facts that shared the winning as-of filed date, when a same-date comparison was required
- `notes`: human-readable clarifications (empty when none)

## Numeric comparison

Values are compared as `decimal.Decimal` quantities with no rounding and no
tolerance. `look_ahead` is `true` when:

- both `as_of` and `latest` exist, and
- `Decimal(as_of.value) != Decimal(latest.value)` or `as_of.unit != latest.unit`

There is no currency conversion. A unit mismatch is a difference, not a
silent rescale.

## Periods

Company facts are either **duration** facts (income-statement concepts such
as revenues and net income; they have a start and an end) or **instant**
facts (balance-sheet concepts such as assets; they have only an end, the
instant at P).

- For an instant concept, `period_start` must be omitted. The period is
  the instant at `period_end`.
- For a duration concept, `period_start` identifies the duration ending
  on P. The same period end can carry a fiscal year, a quarter, or a
  year-to-date duration. Those are different periods.
- If `period_start` is omitted for a duration concept, the engine selects
  the **unique longest duration** in the corpus that ends on P for that
  company and concept (typically the fiscal year). If two or more
  durations share that maximum length, the query is `ambiguous` and the
  caller must supply `period_start`.
- If instant and duration facts both exist for the same concept at P and
  `period_start` is omitted, the query is `ambiguous`.

The engine does not guess a company's fiscal calendar beyond what the
facts themselves contain. Kraft Heinz FY 2017, for example, ends on
`2017-12-30`, not `2017-12-31`.

## Units

Facts are unit-tagged (`USD` in this corpus). If `unit` is omitted:

- if any matching facts are in `USD`, the query uses `USD`;
- otherwise, if every remaining matching fact shares a single unit, the
  query uses that unit;
- otherwise the query is `ambiguous`.

## Selection rule

Among facts that match company, concept, resolved period, and resolved
unit:

1. The as-of candidate set is those facts with `filed <= T`. The latest
   candidate set is all matching facts.
2. In each set, keep the facts with the latest `filed` date.
3. If that date has exactly one fact, it is the selection.
4. If that date has several facts with the same value and unit, apply the
   tie-break to choose which filing is cited. `outcome` remains `ok`.
5. If that date has several facts that disagree in value or unit, apply
   the same tie-break to choose the cited fact, set `outcome` to
   `conflict`, and return the contenders.

The latest selection uses the same rule over the unfiltered candidate set.

## Same-date tie-break

"Later accession" is defined by parsing an EDGAR-style accession
`prefix-yy-seq` (for example `0001637459-19-000049`) and ordering by
`(yy, seq, the full accession string)` as integers on `yy` and `seq`.
The higher key wins.

This definition is used instead of a raw lexicographic comparison of the
whole accession string because the accession prefix is a filer CIK and is
not always the issuer CIK (a third-party filing agent may appear in the
prefix). Year and sequence still give a deterministic "later filing"
order. Two-digit years are compared as integers; the v1 corpus does not
cross the year 2000 boundary.

If an accession does not match `prefix-yy-seq`, it sorts after well-formed
accessions, using the raw string as a final stable key.

## What this is not

- It does not standardize concepts across taxonomy changes (for example
  ASC 606 revenue tag migrations).
- It does not adjust for discontinued-operation recasts, revision-vs-error
  distinctions, or accounting-policy labels. If a later filing reports a
  different number for the same concept and period, `look_ahead` is true,
  regardless of why the number changed.
- It does not cover market prices, shares outstanding as a point-in-time
  price field, or a live multi-thousand-CIK EDGAR crawl.
- It does not assert that the as-of value was economically known to every
  market participant at T — only that a filing in this corpus with that
  accepted date was present.

## Version

`contract_version`: `1.0`
