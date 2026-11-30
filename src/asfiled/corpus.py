"""Load the frozen AsFiled fixture corpus."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterable, Optional

from asfiled.protocol import Fact, decimal_value, normalize_cik, parse_iso_date

CONSTRUCTED_DIRNAME = "constructed"


def default_fixtures_dir() -> Path:
    env = os.environ.get("ASFILED_FIXTURES")
    if env:
        return Path(env)
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "fixtures"
        if (candidate / "universe.json").is_file():
            return candidate
    raise FileNotFoundError(
        "Could not find the AsFiled fixtures directory. Run from a clone of "
        "the repository, install it editable, or set ASFILED_FIXTURES."
    )


class Corpus:
    """An in-memory, offline collection of as-reported facts."""

    def __init__(
        self,
        fixtures_dir: Path,
        facts: list[Fact],
        universe: dict,
        companies: dict[str, dict],
        tickers: dict[str, str],
        concept_meta: dict[tuple[str, str, str], dict],
    ) -> None:
        self.fixtures_dir = fixtures_dir
        self.facts = facts
        self.universe = universe
        self.companies = companies
        self.tickers = tickers
        self.concept_meta = concept_meta

    @classmethod
    def load(
        self_cls,
        fixtures_dir: Optional[Path] = None,
        *,
        include_constructed: bool = False,
        extra_files: Optional[Iterable[Path]] = None,
    ) -> "Corpus":
        root = Path(fixtures_dir) if fixtures_dir else default_fixtures_dir()
        universe_path = root / "universe.json"
        universe = json.loads(universe_path.read_text())
        companies: dict[str, dict] = {}
        tickers: dict[str, str] = {}
        facts: list[Fact] = []
        concept_meta: dict[tuple[str, str, str], dict] = {}

        for entry in universe.get("companies", []):
            cik = normalize_cik(entry["cik"])
            record = dict(entry)
            record["cik"] = cik
            companies[cik] = record
            for ticker in entry.get("tickers", []):
                tickers[ticker.strip().upper()] = cik
            fixture_path = root / entry["fixture"]
            facts.extend(
                _load_fact_file(fixture_path, cik_fallback=cik, concept_meta=concept_meta)
            )

        if include_constructed:
            constructed = root / CONSTRUCTED_DIRNAME
            if constructed.is_dir():
                for path in sorted(constructed.glob("*.json")):
                    facts.extend(_load_fact_file(path, concept_meta=concept_meta, constructed=True, companies=companies, tickers=tickers))

        if extra_files:
            for path in extra_files:
                facts.extend(_load_fact_file(Path(path), concept_meta=concept_meta, constructed=True, companies=companies, tickers=tickers))

        return self_cls(root, facts, universe, companies, tickers, concept_meta)

    def resolve_company(self, company: str) -> str:
        text = company.strip()
        if not text:
            raise ValueError("company is required")
        alias = self.tickers.get(text.upper())
        if alias:
            return alias
        return normalize_cik(text)

    def company_record(self, cik: str) -> dict:
        cik = normalize_cik(cik)
        if cik in self.companies:
            return self.companies[cik]
        return {
            "cik": cik,
            "tickers": [],
            "entity_name": None,
            "display_name": None,
        }

    def facts_for(self, cik: str, taxonomy: str, concept: str) -> list[Fact]:
        cik = normalize_cik(cik)
        return [
            fact
            for fact in self.facts
            if fact.cik == cik and fact.taxonomy == taxonomy and fact.concept == concept
        ]


def _load_fact_file(
    path: Path,
    *,
    cik_fallback: Optional[str] = None,
    concept_meta: dict[tuple[str, str, str], dict],
    constructed: bool = False,
    companies: Optional[dict[str, dict]] = None,
    tickers: Optional[dict[str, str]] = None,
) -> list[Fact]:
    doc = json.loads(path.read_text())
    cik = normalize_cik(doc.get("cik") or cik_fallback or "")
    entity = doc.get("entity_name") or ""
    if constructed and companies is not None and cik not in companies:
        companies[cik] = {
            "cik": cik,
            "tickers": list(doc.get("tickers") or []),
            "entity_name": entity,
            "display_name": doc.get("display_name") or entity,
            "constructed": True,
            "fixture": str(path),
        }
        if tickers:
            for ticker in doc.get("tickers") or []:
                tickers[ticker.strip().upper()] = cik
    for name, meta in (doc.get("concepts") or {}).items():
        taxonomy = meta.get("taxonomy") or "us-gaap"
        concept_meta[(cik, taxonomy, name)] = meta
    facts: list[Fact] = []
    for raw in doc.get("facts") or []:
        start = raw.get("start")
        facts.append(
            Fact(
                cik=cik,
                taxonomy=raw.get("taxonomy") or "us-gaap",
                concept=raw["concept"],
                unit=raw["unit"],
                value=decimal_value(raw["value"]),
                accn=raw["accn"],
                form=raw.get("form") or "",
                filed=parse_iso_date(raw["filed"]),
                period_end=parse_iso_date(raw["end"]),
                period_start=parse_iso_date(start) if start else None,
                fy=raw.get("fy"),
                fp=raw.get("fp"),
                entity_name=entity,
            )
        )
    return facts
