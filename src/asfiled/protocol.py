"""Contract constants and shared types for AsFiled query v1.0."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal, Optional

CONTRACT_VERSION = "1.0"

Outcome = Literal["ok", "missing", "conflict", "ambiguous"]
PeriodType = Literal["duration", "instant"]

DEFAULT_TAXONOMY = "us-gaap"
PREFERRED_UNIT = "USD"


def normalize_cik(value: str | int) -> str:
    digits = "".join(ch for ch in str(value).strip() if ch.isdigit())
    if not digits:
        raise ValueError(f"not a CIK: {value!r}")
    if len(digits) > 10:
        raise ValueError(f"CIK longer than 10 digits: {value!r}")
    return digits.zfill(10)


def parse_concept(concept: str) -> tuple[str, str]:
    text = concept.strip()
    if not text:
        raise ValueError("concept is required")
    if ":" in text:
        taxonomy, _, name = text.partition(":")
        taxonomy = taxonomy.strip()
        name = name.strip()
        if not taxonomy or not name:
            raise ValueError(f"invalid concept: {concept!r}")
        return taxonomy, name
    return DEFAULT_TAXONOMY, text


def format_concept(taxonomy: str, name: str) -> str:
    return f"{taxonomy}:{name}"


def parse_iso_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def decimal_value(value: str | int | Decimal) -> Decimal:
    """Exact decimal from a fixture string or integer. Floats are rejected."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Decimal(value)
    if isinstance(value, str):
        return Decimal(value)
    raise TypeError(f"fact values must be exact decimals, not {type(value).__name__}")


def accession_sort_key(accn: str) -> tuple[int, int, int, str]:
    """Later-accession key: (well_formed, yy, seq, raw). Higher is later.

    Well-formed EDGAR accessions parse as prefix-yy-seq. Accessions that do
    not parse sort before well-formed ones (well_formed=1 vs 0) so a real
    accession wins over a malformed id, then by raw string.
    """
    parts = accn.split("-")
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        return (1, int(parts[1]), int(parts[2]), accn)
    return (0, 0, 0, accn)


@dataclass(frozen=True)
class Fact:
    cik: str
    taxonomy: str
    concept: str
    unit: str
    value: Decimal
    accn: str
    form: str
    filed: date
    period_end: date
    period_start: Optional[date]
    fy: Optional[int]
    fp: Optional[str]
    entity_name: str

    @property
    def period_type(self) -> PeriodType:
        return "duration" if self.period_start is not None else "instant"

    @property
    def qualified_concept(self) -> str:
        return format_concept(self.taxonomy, self.concept)

    def duration_days(self) -> Optional[int]:
        if self.period_start is None:
            return None
        return (self.period_end - self.period_start).days

    def to_dict(self) -> dict[str, Any]:
        return {
            "cik": self.cik,
            "concept": self.qualified_concept,
            "value": format(self.value, "f"),
            "unit": self.unit,
            "accn": self.accn,
            "form": self.form,
            "filed": self.filed.isoformat(),
            "period_start": self.period_start.isoformat() if self.period_start else None,
            "period_end": self.period_end.isoformat(),
            "period_type": self.period_type,
            "fy": self.fy,
            "fp": self.fp,
        }


def values_differ(left: Fact, right: Fact) -> bool:
    return left.value != right.value or left.unit != right.unit
