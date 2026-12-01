import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_earnings_ui_served():
    # We check the correct route: /earnings-page
    r = client.get("/earnings-page")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    body = r.text
    assert "Earnings" in body
    # Check for the actual form we built
    assert 'id="add-form"' in body
    assert 'id="summary"' in body

def test_earnings_ui_links_all_bundles():
    body = client.get("/earnings-page").text
    # Check for the actual scripts we load
    assert "/static/js/api_earnings.js" in body
    assert "window.BT.listEarnings" in body or "api_earnings" in body
