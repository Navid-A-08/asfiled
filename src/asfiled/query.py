"""Official AsFiled query v1.0."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from asfiled.corpus import Corpus
from asfiled.protocol import (
    CONTRACT_VERSION,
    PREFERRED_UNIT,
    Fact,
    Outcome,
    PeriodType,
    accession_sort_key,
    format_concept,
    parse_concept,
    parse_iso_date,
    values_differ,
)


@dataclass
class Query:
    company: str
    as_of: date | str
    period_end: date | str
    concept: str
    period_start: date | str | None = None
    unit: Optional[str] = None

    def normalized(self) -> "Query":
        return Query(
            company=self.company.strip(),
            as_of=parse_iso_date(self.as_of),
            period_end=parse_iso_date(self.period_end),
            concept=self.concept.strip(),
            period_start=parse_iso_date(self.period_start) if self.period_start else None,
            unit=self.unit.strip() if self.unit else None,
        )


@dataclass
class QueryResult:
    contract_version: str
    outcome: Outcome
    look_ahead: bool
    available_in_corpus: bool
    same_date_conflict: bool
    company: dict[str, Any]
    query: dict[str, Any]
    as_of: Optional[dict[str, Any]]
    latest: Optional[dict[str, Any]]
    contenders: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_version": self.contract_version,
            "outcome": self.outcome,
            "look_ahead": self.look_ahead,
            "available_in_corpus": self.available_in_corpus,
            "same_date_conflict": self.same_date_conflict,
            "company": self.company,
            "query": self.query,
            "as_of": self.as_of,
            "latest": self.latest,
            "contenders": self.contenders,
            "notes": self.notes,
        }


def answer(corpus: Corpus, query: Query) -> QueryResult:
    q = query.normalized()
    notes: list[str] = []
    try:
        cik = corpus.resolve_company(q.company)
    except ValueError as exc:
        return _ambiguous(
            corpus,
            q,
            cik=None,
            taxonomy=None,
            concept=None,
            notes=[str(exc)],
        )

    taxonomy, concept_name = parse_concept(q.concept)
    record = corpus.company_record(cik)
    facts = corpus.facts_for(cik, taxonomy, concept_name)
    query_meta = _query_meta(q, cik, taxonomy, concept_name, period_type=None)

    if not facts:
        return QueryResult(
            contract_version=CONTRACT_VERSION,
            outcome="missing",
            look_ahead=False,
            available_in_corpus=False,
            same_date_conflict=False,
            company=_company_payload(record, cik),
            query=query_meta,
            as_of=None,
            latest=None,
            notes=["No facts in the corpus for this company and concept."],
        )

    period = _resolve_period(facts, q, notes)
    if period is None:
        return _ambiguous(
            corpus,
            q,
            cik=cik,
            taxonomy=taxonomy,
            concept=concept_name,
            notes=notes,
        )
    period_start, period_end, period_type = period
    query_meta = _query_meta(q, cik, taxonomy, concept_name, period_type, period_start, period_end)

    matching = [
        fact
        for fact in facts
        if fact.period_end == period_end and fact.period_start == period_start
    ]
    if not matching:
        return QueryResult(
            contract_version=CONTRACT_VERSION,
            outcome="missing",
            look_ahead=False,
            available_in_corpus=False,
            same_date_conflict=False,
            company=_company_payload(record, cik),
            query=query_meta,
            as_of=None,
            latest=None,
            notes=["No facts in the corpus for this concept and period."],
        )

    unit = _resolve_unit(matching, q.unit, notes)
    if unit is None:
        return _ambiguous(
            corpus,
            q,
            cik=cik,
            taxonomy=taxonomy,
            concept=concept_name,
            notes=notes,
            period_type=period_type,
            period_start=period_start,
            period_end=period_end,
        )
    query_meta["unit"] = unit

    unit_matching = [fact for fact in matching if fact.unit == unit]
    as_of_date = q.as_of if isinstance(q.as_of, date) else parse_iso_date(q.as_of)
    as_of_candidates = [fact for fact in unit_matching if fact.filed <= as_of_date]

    as_of_pick, as_of_contenders, as_of_conflict = _select(as_of_candidates)
    latest_pick, _, _ = _select(unit_matching)

    look_ahead = (
        as_of_pick is not None
        and latest_pick is not None
        and values_differ(as_of_pick, latest_pick)
    )

    if as_of_pick is None:
        outcome: Outcome = "missing"
        if latest_pick is not None:
            notes.append(
                f"No filing in the corpus on or before {as_of_date.isoformat()} "
                "reports this concept for the requested period."
            )
    elif as_of_conflict:
        outcome = "conflict"
        notes.append(
            "Two or more filings on the as-of date disagree in value or unit. "
            "The cited fact is the later accession; the others are in contenders."
        )
    else:
        outcome = "ok"

    return QueryResult(
        contract_version=CONTRACT_VERSION,
        outcome=outcome,
        look_ahead=look_ahead,
        available_in_corpus=latest_pick is not None,
        same_date_conflict=as_of_conflict,
        company=_company_payload(record, cik),
        query=query_meta,
        as_of=as_of_pick.to_dict() if as_of_pick else None,
        latest=latest_pick.to_dict() if latest_pick else None,
        contenders=[fact.to_dict() for fact in as_of_contenders] if as_of_conflict else [],
        notes=notes,
    )


def timeline(corpus: Corpus, query: Query) -> dict[str, Any]:
    """Every matching filing for a concept and period, in filed-date order.

    This is a demo convenience built on the official matching rules, not a
    separate contract object. Each event is a selected fact for that filed
    date (same tie-break), with a flag if the date itself conflicts.
    """
    q = query.normalized()
    result = answer(corpus, q)
    events: list[dict[str, Any]] = []
    payload = {
        "contract_version": CONTRACT_VERSION,
        "query": result.query,
        "company": result.company,
        "notes": list(result.notes),
        "events": events,
    }
    if result.outcome == "ambiguous" or not result.available_in_corpus:
        return payload

    cik = result.company["cik"]
    taxonomy, concept_name = parse_concept(result.query["concept"])
    period_end = parse_iso_date(result.query["period_end"])
    period_start = (
        parse_iso_date(result.query["period_start"]) if result.query.get("period_start") else None
    )
    unit = result.query.get("unit")
    facts = [
        fact
        for fact in corpus.facts_for(cik, taxonomy, concept_name)
        if fact.period_end == period_end
        and fact.period_start == period_start
        and (unit is None or fact.unit == unit)
    ]
    by_date: dict[date, list[Fact]] = {}
    for fact in facts:
        by_date.setdefault(fact.filed, []).append(fact)
    prior: Optional[Fact] = None
    for filed in sorted(by_date):
        pick, contenders, conflict = _select(by_date[filed])
        assert pick is not None
        changed = prior is not None and values_differ(prior, pick)
        events.append(
            {
                "filed": filed.isoformat(),
                "fact": pick.to_dict(),
                "revised": changed,
                "same_date_conflict": conflict,
                "contenders": [fact.to_dict() for fact in contenders] if conflict else [],
            }
        )
        prior = pick
    return payload


def _select(candidates: list[Fact]) -> tuple[Optional[Fact], list[Fact], bool]:
    if not candidates:
        return None, [], False
    latest_filed = max(fact.filed for fact in candidates)
    on_date = [fact for fact in candidates if fact.filed == latest_filed]
    on_date.sort(key=lambda fact: accession_sort_key(fact.accn), reverse=True)
    winner = on_date[0]
    distinct = {(fact.value, fact.unit) for fact in on_date}
    return winner, on_date, len(distinct) > 1


def _resolve_period(
    facts: list[Fact], query: Query, notes: list[str]
) -> Optional[tuple[Optional[date], date, PeriodType]]:
    period_end = query.period_end if isinstance(query.period_end, date) else parse_iso_date(query.period_end)
    at_end = [fact for fact in facts if fact.period_end == period_end]
    if query.period_start:
        start = (
            query.period_start
            if isinstance(query.period_start, date)
            else parse_iso_date(query.period_start)
        )
        return start, period_end, "duration"

    instants = [fact for fact in at_end if fact.period_start is None]
    durations = [fact for fact in at_end if fact.period_start is not None]
    if instants and durations:
        notes.append(
            "This concept has both instant and duration facts ending on "
            f"{period_end.isoformat()}. Supply period_start, or query a concept "
            "that is only one period type."
        )
        return None
    if instants and not durations:
        return None, period_end, "instant"
    if not durations:
        # No facts at this end date at all — still resolve as whatever the
        # concept typically is, so the caller gets a clean missing result.
        typical_instant = all(fact.period_start is None for fact in facts)
        if typical_instant:
            return None, period_end, "instant"
        notes.append(
            "No duration in the corpus ends on "
            f"{period_end.isoformat()}, and period_start was omitted."
        )
        # Return a duration with unknown start so answer() can emit missing
        # rather than ambiguous when the period simply is not there? Contract:
        # if start omitted and no durations at P, that's "no facts for this
        # period" / missing, not ambiguous. Use a sentinel by returning
        # a period that will match nothing? Better: return (None, end, duration)
        # would look like instant. I'll return a unique tag via a zero-length
        # impossible start... Cleaner to just return a period_start that cannot
        # match, or handle in caller.
        #
        # Treat as duration with start unresolved-but-not-ambiguous: use a
        # special path. I'll return a marker by putting start as period_end
        # and period type duration only if some other duration exists? No.
        #
        # Simplest: if no facts end on P, choose instant if the concept is
        # typically instant, else leave start as a dedicated "unspecified
        # missing duration" by returning start=period_end (0-length) which
        # almost never matches a real FY. That's hacky.
        #
        # Return (period_end, period_end, "duration") is bad.
        #
        # I'll introduce a third branch in answer() by returning a tuple
        # with a flag. For cleanliness, return None, period_end, "duration"
        # AND add a note, then have answer() treat duration+None start as
        # "no period resolved" only when durations existed mixed...
        #
        # Actually if there are no facts at this end date:
        # - typically instant concept -> instant period, matching empty, missing
        # - typically duration concept -> we cannot pick a start; matching by
        #   (None, end) is empty; outcome missing is correct.
        return None, period_end, "duration" if not typical_instant else "instant"

    lengths = {fact.duration_days() for fact in durations}
    max_len = max(length for length in lengths if length is not None)
    longest = [fact for fact in durations if fact.duration_days() == max_len]
    starts = {fact.period_start for fact in longest}
    if len(starts) > 1:
        notes.append(
            "Several durations ending on "
            f"{period_end.isoformat()} share the maximum length "
            f"({max_len} days). Supply period_start to choose one."
        )
        return None
    start = next(iter(starts))
    notes.append(
        "period_start was omitted; the longest duration ending on "
        f"{period_end.isoformat()} was selected ({start.isoformat()} to "
        f"{period_end.isoformat()}, {max_len} days)."
    )
    return start, period_end, "duration"


def _resolve_unit(facts: list[Fact], requested: Optional[str], notes: list[str]) -> Optional[str]:
    units = {fact.unit for fact in facts}
    if requested:
        if requested not in units:
            notes.append(
                f"No facts with unit {requested!r} exist for this concept and period."
            )
            # Not ambiguous — this is a missing unit. Represent as a unit
            # that matches nothing by returning requested anyway? Then
            # unit_matching is empty and outcome is missing. Yes.
            return requested
        return requested
    if PREFERRED_UNIT in units:
        return PREFERRED_UNIT
    if len(units) == 1:
        return next(iter(units))
    notes.append(
        "Multiple units exist for this concept and period, and none is USD. "
        "Supply the unit explicitly."
    )
    return None


def _company_payload(record: dict, cik: str) -> dict[str, Any]:
    return {
        "cik": cik,
        "tickers": list(record.get("tickers") or []),
        "entity_name": record.get("entity_name"),
        "display_name": record.get("display_name") or record.get("entity_name"),
        "constructed": bool(record.get("constructed")),
    }


def _query_meta(
    query: Query,
    cik: Optional[str],
    taxonomy: Optional[str],
    concept_name: Optional[str],
    period_type: Optional[PeriodType],
    period_start: Optional[date] = None,
    period_end: Optional[date] = None,
) -> dict[str, Any]:
    as_of = query.as_of if isinstance(query.as_of, date) else parse_iso_date(query.as_of)
    end = period_end or (
        query.period_end if isinstance(query.period_end, date) else parse_iso_date(query.period_end)
    )
    start = period_start
    if start is None and query.period_start:
        start = (
            query.period_start
            if isinstance(query.period_start, date)
            else parse_iso_date(query.period_start)
        )
    return {
        "company": query.company,
        "cik": cik,
        "as_of": as_of.isoformat(),
        "concept": format_concept(taxonomy, concept_name) if taxonomy and concept_name else query.concept,
        "period_start": start.isoformat() if start else None,
        "period_end": end.isoformat(),
        "period_type": period_type,
        "unit": query.unit,
    }


def _ambiguous(
    corpus: Corpus,
    query: Query,
    *,
    cik: Optional[str],
    taxonomy: Optional[str],
    concept: Optional[str],
    notes: list[str],
    period_type: Optional[PeriodType] = None,
    period_start: Optional[date] = None,
    period_end: Optional[date] = None,
) -> QueryResult:
    record = corpus.company_record(cik) if cik else {}
    return QueryResult(
        contract_version=CONTRACT_VERSION,
        outcome="ambiguous",
        look_ahead=False,
        available_in_corpus=False,
        same_date_conflict=False,
        company=_company_payload(record, cik) if cik else {"cik": None, "tickers": [], "entity_name": None, "display_name": None},
        query=_query_meta(query, cik, taxonomy, concept, period_type, period_start, period_end),
        as_of=None,
        latest=None,
        notes=notes,
    )
