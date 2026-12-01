"""HTTP tests for /analytics/net-income and /analytics/savings-rate.

Uses far-future months (2099-*) so seeded expenses never interfere.
"""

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


# ---------- 1. Empty / nonexistent user ----------

def test_net_income_empty_user(client):
    body = client.get("/analytics/net-income", params={
        "user_id": 999999, "role": "user", "months": 12,
    }).json()
    assert body["months"] == []
    assert body["months_count"] == 0
    assert body["best_streak"] is None
    assert body["worst_streak"] is None
    assert body["total_income_paise"] == 0
    assert body["total_expense_paise"] == 0


# ---------- 2. Months sorted ascending ----------

def test_net_income_months_sorted(client, user_ids):
    u1, _ = user_ids
    for m in ("2099-03", "2099-01", "2099-02"):
        client.post("/earnings", json={
            "amount_paise": 100, "date": f"{m}-15",
            "source": "gift", "user_id": u1,
        })
    body = client.get("/analytics/net-income", params={
        "user_id": u1, "role": "user", "months": 60,
    }).json()
    months = [r["month"] for r in body["months"]]
    assert months == sorted(months)
    for m in ("2099-01", "2099-02", "2099-03"):
        assert m in months


# ---------- 3. net_paise = income - expense ----------

def test_net_income_correct_net(client, user_ids):
    u1, _ = user_ids
    client.post("/earnings", json={
        "amount_paise": 100_00, "date": "2099-06-15",
        "source": "stipend", "user_id": u1,
    })
    client.post("/earnings", json={
        "amount_paise": 50_00, "date": "2099-06-20",
        "source": "freelance", "user_id": u1,
    })
    body = client.get("/analytics/net-income", params={
        "user_id": u1, "role": "user", "months": 60,
    }).json()
    june = next(r for r in body["months"] if r["month"] == "2099-06")
    assert june["income_paise"] == 150_00
    assert june["expense_paise"] == 0
    assert june["net_paise"] == 150_00
    # 150_00 / 150_00 = 100%
    assert june["savings_rate_pct"] == 100.0


# ---------- 4. Best / worst streak on a controlled series ----------

def test_net_income_streak(client):
    """Series [ +100, -200, -100, +300 ] rupees (paise scaled by 100).
       best  = +300 (April only)
       worst = -300 (Feb+Mar)

    Uses a fresh temp user with zero seed data ? otherwise the shared user's
    seeded expenses (14M+ paise across 3 months, no income) dominate the
    "worst streak" comparison and the assertion fails against the wrong
    number. Creating a temp user keeps this test hermetic.
    """
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, bio) "
            "VALUES (?, ?, ?, ?)",
            ("__test_streak_user__", "x", "user", "streak test fixture"),
        )
        temp_uid = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    try:
        plan = [
            ("2099-01", 100_00,    0),
            ("2099-02",     0, 200_00),
            ("2099-03",     0, 100_00),
            ("2099-04", 300_00,    0),
        ]
        for month, inc, exp in plan:
            if inc:
                client.post("/earnings", json={
                    "amount_paise": inc, "date": f"{month}-15",
                    "source": "stipend", "user_id": temp_uid,
                })
            if exp:
                client.post("/expenses", json={
                    "amount_paise": exp, "date": f"{month}-15",
                    "category_id": 1, "description": "iso-test streak",
                    "payment_mode": "upi", "user_id": temp_uid,
                })

        body = client.get("/analytics/net-income", params={
            "user_id": temp_uid, "role": "user", "months": 60,
        }).json()

        best = body["best_streak"]
        worst = body["worst_streak"]

        assert best is not None
        assert best["sum_paise"] == 300_00
        assert best["from_month"] == "2099-04"
        assert best["to_month"] == "2099-04"
        assert best["window_months"] == 1

        assert worst is not None
        assert worst["sum_paise"] == -300_00
        assert worst["from_month"] == "2099-02"
        assert worst["to_month"] == "2099-03"
        assert worst["window_months"] == 2
    finally:
        conn = get_conn()
        try:
            conn.execute("DELETE FROM earnings WHERE user_id = ?", (temp_uid,))
            conn.execute("DELETE FROM expenses WHERE user_id = ?", (temp_uid,))
            conn.execute("DELETE FROM users WHERE id = ?", (temp_uid,))
            conn.commit()
        finally:
            conn.close()


# ---------- 5. Savings rate with income ----------

def test_savings_rate_with_income(client, user_ids):
    u1, _ = user_ids
    # Three months with varied rates: 50%, 100%, -50%
    schedule = [
        ("2099-05", 100_00,   50_00),   # 50%
        ("2099-06", 200_00,    0),
        ("2099-07", 100_00,  150_00),   # -50%
    ]
    for month, inc, exp in schedule:
        client.post("/earnings", json={
            "amount_paise": inc, "date": f"{month}-15",
            "source": "stipend", "user_id": u1,
        })
        if exp:
            client.post("/expenses", json={
                "amount_paise": exp, "date": f"{month}-15",
                "category_id": 1, "description": "iso-test rate",
                "payment_mode": "upi", "user_id": u1,
            })

    body = client.get("/analytics/savings-rate", params={
        "user_id": u1, "role": "user", "months": 60,
    }).json()

    assert body["months_with_income"] >= 3
    assert body["median_pct"] is not None
    assert body["p10_pct"] is not None
    assert body["p90_pct"] is not None
    # P10 <= median <= P90
    assert body["p10_pct"] <= body["median_pct"] <= body["p90_pct"]
    # All three constructed rates should be in the reported list
    listed = {r["month"]: r["rate_pct"] for r in body["rates_by_month"]}
    assert listed["2099-05"] == 50.0
    assert listed["2099-06"] == 100.0
    assert listed["2099-07"] == -50.0


# ---------- 6. Savings rate with no income ----------

def test_savings_rate_no_income(client):
    body = client.get("/analytics/savings-rate", params={
        "user_id": 999999, "role": "user", "months": 12,
    }).json()
    assert body["months_with_income"] == 0
    assert body["median_pct"] is None
    assert body["p10_pct"] is None
    assert body["p90_pct"] is None
    assert body["rates_by_month"] == []


# ---------- 7. Admin aggregates users' income ----------

def test_admin_aggregates_income(client, user_ids):
    u1, u2 = user_ids
    for uid in (u1, u2):
        client.post("/earnings", json={
            "amount_paise": 1_00, "date": "2099-08-15",
            "source": "gift", "user_id": uid,
        })

    per_user = client.get("/analytics/net-income", params={
        "user_id": u1, "role": "user", "months": 60,
    }).json()
    admin = client.get("/analytics/net-income", params={
        "user_id": u1, "role": "admin", "months": 60,
    }).json()

    aug_user = next(r for r in per_user["months"] if r["month"] == "2099-08")
    aug_admin = next(r for r in admin["months"] if r["month"] == "2099-08")

    assert aug_user["income_paise"] == 1_00
    # Both users contributed 1_00, so admin sees 2_00
    assert aug_admin["income_paise"] == 2_00
