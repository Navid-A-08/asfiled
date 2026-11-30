"""Command-line entry point for AsFiled."""

from __future__ import annotations

import argparse
import json
import sys

from asfiled.query import Query, answer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="asfiled",
        description="AsFiled: official as-of queries over as-reported SEC company facts.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Serve the local demo UI on loopback.")
    serve.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    serve.add_argument("--port", type=int, default=8770, help="Port (default: 8770).")

    query = sub.add_parser("query", help="Run one official query and print JSON.")
    query.add_argument("--company", required=True, help="CIK or fixture ticker alias.")
    query.add_argument("--as-of", required=True, dest="as_of", help="Inclusive as-of date (YYYY-MM-DD).")
    query.add_argument("--period-end", required=True, dest="period_end", help="Period end date (YYYY-MM-DD).")
    query.add_argument("--period-start", dest="period_start", default=None, help="Duration start date, if any.")
    query.add_argument("--concept", required=True, help="Accounting concept, e.g. us-gaap:NetIncomeLoss.")
    query.add_argument("--unit", default=None, help="Unit (default: USD when present).")

    args = parser.parse_args(argv)
    if args.command == "serve":
        from asfiled.serve import serve as serve_app

        serve_app(host=args.host, port=args.port)
        return 0

    from asfiled.corpus import Corpus

    corpus = Corpus.load()
    result = answer(
        corpus,
        Query(
            company=args.company,
            as_of=args.as_of,
            period_end=args.period_end,
            period_start=args.period_start,
            concept=args.concept,
            unit=args.unit,
        ),
    )
    json.dump(result.to_dict(), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
