"""Loopback-only local demo server."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from asfiled.corpus import Corpus
from asfiled.protocol import CONTRACT_VERSION
from asfiled.query import Query as OfficialQuery
from asfiled.query import answer, timeline
from asfiled.workbook import universe_payload, workbook

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8770


@lru_cache(maxsize=1)
def get_corpus() -> Corpus:
    return Corpus.load()


def create_app() -> FastAPI:
    app = FastAPI(
        title="AsFiled",
        version="0.1.0",
        description="Official as-of query over as-reported SEC company facts.",
    )

    @app.get("/api/health")
    def health() -> dict:
        return {"ok": True, "contract_version": CONTRACT_VERSION, "name": "AsFiled"}

    @app.get("/api/companies")
    def companies() -> dict:
        return universe_payload(get_corpus())

    @app.get("/api/query")
    def official_query(
        company: str = Query(..., description="CIK or fixture ticker alias"),
        as_of: str = Query(..., description="Inclusive as-of date, YYYY-MM-DD"),
        period_end: str = Query(...),
        concept: str = Query(...),
        period_start: str | None = None,
        unit: str | None = None,
    ) -> dict:
        result = answer(
            get_corpus(),
            OfficialQuery(
                company=company,
                as_of=as_of,
                period_end=period_end,
                period_start=period_start,
                concept=concept,
                unit=unit,
            ),
        )
        return result.to_dict()

    @app.get("/api/timeline")
    def official_timeline(
        company: str,
        as_of: str,
        period_end: str,
        concept: str,
        period_start: str | None = None,
        unit: str | None = None,
    ) -> dict:
        return timeline(
            get_corpus(),
            OfficialQuery(
                company=company,
                as_of=as_of,
                period_end=period_end,
                period_start=period_start,
                concept=concept,
                unit=unit,
            ),
        )

    @app.get("/api/workbook")
    def official_workbook(
        company: str,
        as_of: str,
        period_id: str | None = None,
        period_start: str | None = None,
        period_end: str | None = None,
        timeline_concept: str | None = None,
    ) -> dict:
        try:
            return workbook(
                get_corpus(),
                company=company,
                as_of=as_of,
                period_id=period_id,
                period_start=period_start,
                period_end=period_end,
                timeline_concept=timeline_concept,
            )
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()


def serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    import uvicorn

    uvicorn.run(
        "asfiled.serve:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )
