"""Demo workbook: official queries for a company's featured line items."""

from __future__ import annotations

from typing import Any, Optional

from asfiled.corpus import Corpus
from asfiled.protocol import CONTRACT_VERSION
from asfiled.query import Query, answer, timeline


def workbook(
    corpus: Corpus,
    company: str,
    as_of: str,
    period_id: Optional[str] = None,
    period_start: Optional[str] = None,
    period_end: Optional[str] = None,
    timeline_concept: Optional[str] = None,
) -> dict[str, Any]:
    cik = corpus.resolve_company(company)
    record = corpus.company_record(cik)
    periods = list(record.get("featured_periods") or [])
    selected = None
    if period_id:
        selected = next((p for p in periods if p["id"] == period_id), None)
        if selected is None:
            raise KeyError(f"unknown period_id: {period_id}")
    elif period_end:
        selected = {
            "id": None,
            "label": None,
            "period_start": period_start,
            "period_end": period_end,
        }
    elif record.get("default_period_id"):
        selected = next(p for p in periods if p["id"] == record["default_period_id"])
    elif periods:
        selected = periods[0]
    else:
        raise ValueError("a period_end or featured period_id is required")

    p_start = selected.get("period_start")
    p_end = selected["period_end"]
    items = []
    look_ahead_any = False
    for line in record.get("line_items") or []:
        instant = bool(line.get("instant"))
        query = Query(
            company=cik,
            as_of=as_of,
            period_end=p_end,
            period_start=None if instant else p_start,
            concept=line["concept"],
        )
        result = answer(corpus, query)
        look_ahead_any = look_ahead_any or result.look_ahead
        items.append(
            {
                "label": line["label"],
                "instant": instant,
                "result": result.to_dict(),
            }
        )

    concept = timeline_concept or record.get("default_timeline_concept") or (
        record.get("line_items") or [{}]
    )[0].get("concept")
    trail = None
    if concept:
        # Assets timelines are instants at period end; income/revenue use the duration.
        instant_concepts = {
            line["concept"]
            for line in record.get("line_items") or []
            if line.get("instant")
        }
        trail = timeline(
            corpus,
            Query(
                company=cik,
                as_of=as_of,
                period_end=p_end,
                period_start=None if concept in instant_concepts else p_start,
                concept=concept,
            ),
        )

    return {
        "contract_version": CONTRACT_VERSION,
        "company": {
            "cik": cik,
            "tickers": list(record.get("tickers") or []),
            "entity_name": record.get("entity_name"),
            "display_name": record.get("display_name") or record.get("entity_name"),
            "blurb": record.get("blurb"),
        },
        "as_of": as_of,
        "period": selected,
        "look_ahead": look_ahead_any,
        "line_items": items,
        "timeline": trail,
    }


def universe_payload(corpus: Corpus) -> dict[str, Any]:
    return {
        "contract_version": CONTRACT_VERSION,
        "companies": [
            {
                "cik": c["cik"],
                "tickers": c.get("tickers") or [],
                "entity_name": c.get("entity_name"),
                "display_name": c.get("display_name") or c.get("entity_name"),
                "blurb": c.get("blurb"),
                "former_names": c.get("former_names") or [],
                "featured_periods": c.get("featured_periods") or [],
                "line_items": c.get("line_items") or [],
                "default_period_id": c.get("default_period_id"),
                "default_timeline_concept": c.get("default_timeline_concept"),
                "presets": c.get("presets") or [],
            }
            for c in corpus.universe.get("companies", [])
        ],
    }
