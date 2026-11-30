from fastapi.testclient import TestClient

from asfiled.protocol import CONTRACT_VERSION
from asfiled.serve import create_app


def test_health_and_official_query_endpoints():
    client = TestClient(create_app())
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["contract_version"] == CONTRACT_VERSION

    home = client.get("/")
    assert home.status_code == 200
    assert "AsFiled" in home.text
    assert "look-ahead" in home.text.lower() or "look-ahead" in home.text

    companies = client.get("/api/companies")
    assert companies.status_code == 200
    tickers = {
        ticker
        for row in companies.json()["companies"]
        for ticker in row["tickers"]
    }
    assert tickers == {"KHC", "BHC", "AAPL"}

    query = client.get(
        "/api/query",
        params={
            "company": "KHC",
            "as_of": "2019-06-06",
            "period_start": "2017-01-01",
            "period_end": "2017-12-30",
            "concept": "us-gaap:NetIncomeLoss",
        },
    )
    assert query.status_code == 200
    payload = query.json()
    assert payload["look_ahead"] is True
    assert payload["as_of"]["value"] == "10999000000"

    book = client.get(
        "/api/workbook",
        params={"company": "AAPL", "as_of": "2022-10-01", "period_id": "fy2021"},
    )
    assert book.status_code == 200
    assert book.json()["look_ahead"] is False
