"""Regression tests for /earnings-ui and api_earnings.js assets."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_earnings_ui_served(client):
    r = client.get("/earnings-ui")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    body = r.text
    assert "Earnings" in body
    assert 'id="tab-earnings"' in body
    assert 'id="tab-net-analytics"' in body
    assert 'id="tab-summary"' in body


def test_earnings_ui_links_all_bundles(client):
    body = client.get("/earnings-ui").text
    assert "/static/js/chart.min.js" in body
    assert "/static/js/api_earnings.js" in body


def test_api_earnings_js_served(client):
    r = client.get("/static/js/api_earnings.js")
    assert r.status_code == 200
    text = r.text
    assert "listEarnings" in text
    assert "naturalSummary" in text
    # Rupee must be present (either literal or \u20b9 escape in source)
    assert ("\u20b9" in text) or ("\\u20b9" in text), "rupee symbol missing from api_earnings.js"


def test_summary_money_returns_real_rupee():
    from backend.services.summary_service import _money
    assert _money(0) == "\u20b90"
    assert _money(12345) == "\u20b9123.45"
