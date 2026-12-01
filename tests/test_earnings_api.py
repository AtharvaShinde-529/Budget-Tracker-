"""HTTP-level tests for /earnings routes (Phase B.2)."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.db import get_conn
from backend.services import earning_service as es_mod
from backend.services import expense_service as xs_mod


def _cleanup_tables():
    """Wipe rows this test file creates. Safe ? no seed rows live here.

    earnings table is populated only by our own tests; iso-test expenses are
    tagged uniquely. This keeps each test isolated AND prevents subsequent
    test modules (test_expense_service) from tripping over foreign-key
    constraints when their fixtures call seed(force=True).
    """
    conn = get_conn()
    try:
        conn.execute("DELETE FROM earnings")
        conn.execute("DELETE FROM expenses WHERE description LIKE 'iso-test%'")
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:      # triggers seed() via startup event
        yield c


@pytest.fixture(autouse=True)
def reset_state():
    """Reset global undo stacks and DB rows this file may have created.

    Cleanup runs before AND after each test so:
      - tests never see each other's data (fixes the "2 vs 1" collision in
        test_search_earnings_range), and
      - later test modules that call seed(force=True) do not hit foreign-key
        errors from orphaned earnings rows.
    """
    es_mod.GLOBAL_EARNING_UNDO_STACK._a.clear()
    es_mod.GLOBAL_EARNING_REDO_STACK._a.clear()
    xs_mod.GLOBAL_UNDO_STACK._a.clear()
    xs_mod.GLOBAL_REDO_STACK._a.clear()

    _cleanup_tables()
    yield
    _cleanup_tables()


@pytest.fixture(scope="module")
def user_ids():
    with get_conn() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT id FROM users WHERE role='user' ORDER BY id"
        ).fetchall()]
    assert len(rows) >= 2, "seed must create at least two user-role accounts"
    return rows[0]["id"], rows[1]["id"]


# ---------- 1. GET /earnings ----------

def test_get_earnings_returns_sorted_result(client, user_ids):
    u1, _ = user_ids
    # Seed 2 known earnings for user 1
    for amt in (300, 100, 200):
        r = client.post("/earnings", json={
            "amount_paise": amt, "date": "2026-11-01",
            "source": "gift", "user_id": u1,
        })
        assert r.status_code == 200

    resp = client.get("/earnings", params={
        "user_id": u1, "role": "user",
        "field": "amount_paise", "order": "asc", "algo": "merge_sort",
    })
    assert resp.status_code == 200
    body = resp.json()

    assert body["field"] == "amount_paise"
    assert body["order"] == "asc"
    assert body["stats"]["algorithm"] == "merge_sort"
    assert body["stats"]["comparisons"] > 0

    amounts = [r["amount_paise"] for r in body["rows"]]
    assert amounts == sorted(amounts), f"not sorted: {amounts}"


# ---------- 2. POST /earnings ----------

def test_create_earning_via_post(client, user_ids):
    u1, _ = user_ids
    resp = client.post("/earnings", json={
        "amount_paise": 500000, "date": "2026-11-15",
        "source": "stipend", "description": "Monthly stipend",
        "user_id": u1,
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "created"
    assert body["id"] > 0
    assert body["undo_redo"]["undo_available"] is True


# ---------- 3. PATCH /earnings/{id} ----------

def test_update_earning_via_patch(client, user_ids):
    u1, _ = user_ids
    created = client.post("/earnings", json={
        "amount_paise": 100, "date": "2026-11-01",
        "source": "gift", "description": "orig", "user_id": u1,
    }).json()

    resp = client.patch(f"/earnings/{created['id']}", json={
        "amount_paise": 999, "description": "updated",
    })
    assert resp.status_code == 200
    assert resp.json()["status"] == "updated"

    # Confirm via GET
    rows = client.get("/earnings", params={
        "user_id": u1, "role": "user", "field": "date", "algo": "merge_sort",
    }).json()["rows"]
    row = next(r for r in rows if r["id"] == created["id"])
    assert row["amount_paise"] == 999
    assert row["description"] == "updated"


# ---------- 4. DELETE /earnings/{id} ----------

def test_delete_earning_via_delete(client, user_ids):
    u1, _ = user_ids
    created = client.post("/earnings", json={
        "amount_paise": 100, "date": "2026-11-01",
        "source": "gift", "user_id": u1,
    }).json()

    resp = client.delete(f"/earnings/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "deleted"

    rows = client.get("/earnings", params={
        "user_id": u1, "role": "user", "field": "date", "algo": "merge_sort",
    }).json()["rows"]
    assert not any(r["id"] == created["id"] for r in rows)


def test_delete_missing_earning_returns_404(client):
    resp = client.delete("/earnings/999999")
    assert resp.status_code == 404


# ---------- 5. GET /earnings/search ----------

def test_search_earnings_range(client, user_ids):
    u1, _ = user_ids
    for d, amt in [("2026-11-01", 100), ("2026-11-15", 200), ("2026-11-30", 300)]:
        client.post("/earnings", json={
            "amount_paise": amt, "date": d,
            "source": "freelance", "description": f"invoice {d}",
            "user_id": u1,
        })

    resp = client.get("/earnings/search", params={
        "from_date": "2026-11-10", "to_date": "2026-11-20",
        "user_id": u1, "role": "user",
    })
    assert resp.status_code == 200
    body = resp.json()
    dates = {r["date"] for r in body["rows"]}
    assert dates == {"2026-11-15"}
    assert body["binary_search_comparisons"] > 0
    assert body["total_count"] == 1


# ---------- 6. POST /earnings/undo + /redo ----------

def test_undo_redo_roundtrip_via_api(client, user_ids):
    u1, _ = user_ids
    created = client.post("/earnings", json={
        "amount_paise": 777, "date": "2026-11-10",
        "source": "scholarship", "description": "Roundtrip",
        "user_id": u1,
    }).json()
    eid = created["id"]

    # Undo ? earning gone
    undo_resp = client.post("/earnings/undo")
    assert undo_resp.status_code == 200
    assert undo_resp.json()["redo_available"] is True

    rows = client.get("/earnings", params={
        "user_id": u1, "role": "user", "field": "date", "algo": "merge_sort",
    }).json()["rows"]
    assert not any(r["id"] == eid for r in rows)

    # Redo ? earning back
    redo_resp = client.post("/earnings/redo")
    assert redo_resp.status_code == 200

    rows = client.get("/earnings", params={
        "user_id": u1, "role": "user", "field": "date", "algo": "merge_sort",
    }).json()["rows"]
    assert any(r["id"] == eid for r in rows)


# ---------- 7. User scoping at HTTP layer ----------

def test_earnings_scoped_by_user_id(client, user_ids):
    u1, u2 = user_ids
    e1 = client.post("/earnings", json={
        "amount_paise": 111, "date": "2026-11-01",
        "source": "gift", "user_id": u1,
    }).json()
    e2 = client.post("/earnings", json={
        "amount_paise": 222, "date": "2026-11-01",
        "source": "gift", "user_id": u2,
    }).json()

    u1_ids = {r["id"] for r in client.get("/earnings", params={
        "user_id": u1, "role": "user", "field": "date", "algo": "merge_sort",
    }).json()["rows"]}
    u2_ids = {r["id"] for r in client.get("/earnings", params={
        "user_id": u2, "role": "user", "field": "date", "algo": "merge_sort",
    }).json()["rows"]}

    assert e1["id"] in u1_ids
    assert e1["id"] not in u2_ids
    assert e2["id"] in u2_ids
    assert e2["id"] not in u1_ids


# ---------- 8. Cross-service undo isolation (API layer) ----------

def test_earning_undo_does_not_affect_expense_undo(client, user_ids):
    """After creating one of each, undoing an earning must only touch earnings."""
    u1, _ = user_ids

    exp = client.post("/expenses", json={
        "amount_paise": 5000, "date": "2026-11-01",
        "category_id": 1, "description": "iso-test exp",
        "payment_mode": "upi", "user_id": u1,
    }).json()
    exp_id = exp["id"]

    ern = client.post("/earnings", json={
        "amount_paise": 9000, "date": "2026-11-01",
        "source": "freelance", "description": "iso-test ern", "user_id": u1,
    }).json()
    ern_id = ern["id"]

    # Both stacks now have 1 entry each. Undo ONLY the earning.
    resp = client.post("/earnings/undo")
    assert resp.status_code == 200

    # Earning gone, expense untouched
    exp_rows = client.get("/expenses", params={
        "user_id": u1, "role": "user",
        "field": "amount_paise", "algo": "merge_sort",
    }).json()["rows"]
    ern_rows = client.get("/earnings", params={
        "user_id": u1, "role": "user",
        "field": "date", "algo": "merge_sort",
    }).json()["rows"]

    assert any(r["id"] == exp_id for r in exp_rows), "expense was wrongly undone"
    assert not any(r["id"] == ern_id for r in ern_rows), "earning undo failed"

    # The expense undo stack still has 1 entry; the earning undo has 0.
    exp_status = client.get("/undo-redo-status").json()
    ern_status = client.get("/earnings/undo-redo-status").json()
    assert exp_status["undo_depth"] == 1
    assert ern_status["undo_depth"] == 0
    assert ern_status["redo_depth"] == 1
