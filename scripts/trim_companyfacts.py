#!/usr/bin/env python3
"""Trim raw SEC companyfacts JSON into small AsFiled fixtures."""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FETCH = Path(os.environ.get("ASFILED_RAW_COMPANYFACTS", ROOT / "_fetch"))
OUT = ROOT / "fixtures" / "companies"

KEEP = [
    "Revenues",
    "SalesRevenueNet",
    "SalesRevenueGoodsNet",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "NetIncomeLoss",
    "ProfitLoss",
    "Assets",
]

SOURCES = {
    "0001637459": {
        "raw": "khc.json",
        "url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0001637459.json",
    },
    "0000885590": {
        "raw": "plug.json",
        "url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0000885590.json",
    },
    "0000320193": {
        "raw": "aapl.json",
        "url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json",
    },
}

RETRIEVED = "2026-11-30"
ATTRIBUTION = (
    "Trimmed excerpt of the SEC EDGAR Company Facts API "
    "(https://data.sec.gov). This is a work of the U.S. government "
    "and is not subject to copyright in the United States (17 U.S.C. § 105)."
)


def trim_one(cik: str, meta: dict) -> dict:
    raw = json.loads((FETCH / meta["raw"]).read_text())
    reported_cik = str(raw.get("cik", cik)).zfill(10)
    gaap = raw.get("facts", {}).get("us-gaap", {})
    concepts = {}
    facts = []
    for concept in KEEP:
        if concept not in gaap:
            continue
        block = gaap[concept]
        concepts[concept] = {
            "taxonomy": "us-gaap",
            "label": block.get("label"),
            "description": block.get("description"),
        }
        for unit, rows in (block.get("units") or {}).items():
            for r in rows:
                if not r.get("filed") or not r.get("accn") or "val" not in r or not r.get("end"):
                    continue
                val = r["val"]
                # Store as a decimal string; preserve ints exactly.
                if isinstance(val, bool):
                    continue
                if isinstance(val, int):
                    value = str(val)
                else:
                    value = format(val, "f") if isinstance(val, float) else str(val)
                facts.append(
                    {
                        "concept": concept,
                        "taxonomy": "us-gaap",
                        "unit": unit,
                        "start": r.get("start"),
                        "end": r["end"],
                        "value": value,
                        "accn": r["accn"],
                        "form": r.get("form"),
                        "filed": r["filed"],
                        "fy": r.get("fy"),
                        "fp": r.get("fp"),
                    }
                )
    facts.sort(key=lambda f: (f["concept"], f["end"], f.get("start") or "", f["filed"], f["accn"]))
    return {
        "source": {
            "api": "SEC EDGAR Company Facts",
            "url": meta["url"],
            "retrieved": RETRIEVED,
            "attribution": ATTRIBUTION,
            "trimmed": (
                "This file keeps only selected us-gaap concepts and fact fields "
                "needed for the AsFiled v1 demo and tests. It is not a complete companyfacts dump."
            ),
        },
        "cik": reported_cik,
        "entity_name": raw.get("entityName"),
        "concepts": concepts,
        "facts": facts,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for cik, meta in SOURCES.items():
        doc = trim_one(cik, meta)
        path = OUT / f"{doc['cik']}.json"
        path.write_text(json.dumps(doc, indent=2, sort_keys=False) + "\n")
        size = path.stat().st_size
        print(f"{path.name}: {len(doc['facts'])} facts, {len(doc['concepts'])} concepts, {size} bytes")


if __name__ == "__main__":
    main()
