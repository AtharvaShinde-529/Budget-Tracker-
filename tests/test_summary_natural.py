"""HTTP tests for /summary/natural (Phase B.4)."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.db import get_conn
from backend.services import earning_service as es_mod


def _cleanup():
    conn = get_conn()
    try:
        conn.execute("DELETE FROM earnings")
        conn.execute("DELETE FROM expenses WHERE description LIKE 'iso-test%'")
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def reset_state():
    es_mod.GLOBAL_EARNING_UNDO_STACK._a.clear()
    es_mod.GLOBAL_EARNING_REDO_STACK._a.clear()
    _cleanup()
    yield
    _cleanup()


@pytest.fixture(scope="module")
def user_ids():
    with get_conn() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT id FROM users WHERE role='user' ORDER BY id"
        ).fetchall()]
    assert len(rows) >= 2
    return rows[0]["id"], rows[1]["id"]


def _make_temp_user(name="__test_summary_user__"):
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, bio) "
            "VALUES (?, ?, ?, ?)",
            (name, "x", "user", "summary test fixture"),
        )
        uid = cur.lastrowid
        conn.commit()
        return uid
    finally:
        conn.close()


def _drop_temp_user(uid):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM earnings WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM expenses WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM users WHERE id = ?", (uid,))
        conn.commit()
    finally:
        conn.close()


# ---------- 1. Shape on shared user ----------

def test_summary_shape_on_shared_user(client, user_ids):
    u1, _ = user_ids
    body = client.get("/summary/natural", params={
        "user_id": u1, "role": "user", "period": "month",
    }).json()

    assert isinstance(body["text"], str) and body["text"]
    assert isinstance(body["sections"], list) and body["sections"]
    assert body["period"] == "month"
    assert "generated_at" in body
    assert "algorithm_stats" in body

    for s in body["sections"]:
        assert {"kind", "text", "data"} <= set(s.keys())
        assert isinstance(s["text"], str) and s["text"]

    kinds = {s["kind"] for s in body["sections"]}
    # The six mandatory section kinds
    for required in ("spend", "trend", "category", "streak", "savings", "duplicates"):
        assert required in kinds, f"missing section kind: {required}"


# ---------- 2. Specific text on a hermetic temp user ----------

def test_summary_spend_text_on_temp_user(client):
    uid = _make_temp_user()
    try:
        d_this = (date.today() - timedelta(days=5)).isoformat()
        client.post("/expenses", json={
            "amount_paise": 5_00, "date": d_this,
            "category_id": 1, "description": "iso-test spend",
            "payment_mode": "upi", "user_id": uid,
        })

        body = client.get("/summary/natural", params={
            "user_id": uid, "role": "user", "period": "month",
        }).json()

        # Spend section: ?5 in the last 30 days
        spend = next(s for s in body["sections"] if s["kind"] == "spend")
        assert "\u20b9"+"5" in spend["text"]
        assert "30 days" in spend["text"]
        assert spend["data"]["spent_paise"] == 5_00

        # Trend: no prior period
        trend = next(s for s in body["sections"] if s["kind"] == "trend")
        assert "No spending in the previous 30 days" in trend["text"]

        # Full text contains both facts
        assert "\u20b9"+"5" in body["text"]
        assert "No spending in the previous" in body["text"]
    finally:
        _drop_temp_user(uid)


# ---------- 3. Trend direction on temp user ----------

def test_summary_trend_direction(client):
    uid = _make_temp_user(name="__test_summary_trend__")
    try:
        # This period: 100_00; previous period: 50_00 ? 100% more
        d_this = (date.today() - timedelta(days=5)).isoformat()
        d_prev = (date.today() - timedelta(days=45)).isoformat()
        for d, amt in ((d_this, 100_00), (d_prev, 50_00)):
            client.post("/expenses", json={
                "amount_paise": amt, "date": d,
                "category_id": 1, "description": "iso-test trend",
                "payment_mode": "upi", "user_id": uid,
            })

        body = client.get("/summary/natural", params={
            "user_id": uid, "role": "user", "period": "month",
        }).json()

        trend = next(s for s in body["sections"] if s["kind"] == "trend")
        # (100-50)/50 = 100% more
        assert "100" in trend["text"] and "more" in trend["text"]
    finally:
        _drop_temp_user(uid)


# ---------- 4. All three periods accepted ----------

def test_summary_all_periods(client, user_ids):
    u1, _ = user_ids
    for period, label in (("month", "30 days"), ("quarter", "90 days"), ("year", "365 days")):
        body = client.get("/summary/natural", params={
            "user_id": u1, "role": "user", "period": period,
        }).json()
        assert body["period"] == period
        spend = next(s for s in body["sections"] if s["kind"] == "spend")
        assert label in spend["text"]


# ---------- 5. Invalid period rejected ----------

def test_summary_invalid_period_rejected(client):
    resp = client.get("/summary/natural", params={
        "user_id": 2, "role": "user", "period": "week",
    })
    # Query(Literal[...]) -> 422 on validation failure
    assert resp.status_code == 422


# ---------- 6. Empty user falls back gracefully ----------

def test_summary_empty_user(client):
    resp = client.get("/summary/natural", params={
        "user_id": 999999, "role": "user", "period": "month",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["text"]  # non-empty even with no data
    spend = next(s for s in body["sections"] if s["kind"] == "spend")
    assert "\u20b9"+"0" in spend["text"]
    savings = next(s for s in body["sections"] if s["kind"] == "savings")
    assert "Not enough income" in savings["text"]
