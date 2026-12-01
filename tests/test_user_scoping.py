"""Regression test for user-scoping on /expenses (Phase A badge fix)."""
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.db import get_conn


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _user_ids():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, username FROM users WHERE role = 'user' ORDER BY id"
        ).fetchall()
    return [dict(r) for r in rows]


def _rows_for(client, uid, role):
    r = client.get("/expenses", params={
        "user_id": uid, "role": role,
        "field": "amount_paise", "algo": "merge_sort",
    })
    r.raise_for_status()
    return r.json()["rows"]


def test_each_user_sees_distinct_rows(client):
    users = _user_ids()
    assert len(users) >= 2, "seed must create at least two user-role accounts"

    counts = []
    totals = []
    for u in users:
        rows = _rows_for(client, u["id"], "user")
        counts.append(len(rows))
        totals.append(sum(r["amount_paise"] for r in rows))

    assert len(set(counts)) == len(counts), f"row counts collide: {counts}"
    assert len(set(totals)) == len(totals), f"totals collide: {totals}"


def test_admin_sees_union_of_users(client):
    users = _user_ids()
    per_user_counts = [len(_rows_for(client, u["id"], "user")) for u in users]
    admin_rows = _rows_for(client, 1, "admin")
    assert len(admin_rows) == sum(per_user_counts), (
        f"admin sees {len(admin_rows)} rows, expected {sum(per_user_counts)}"
    )


def test_admin_role_ignores_user_id(client):
    admin_a = _rows_for(client, 1, "admin")
    admin_b = _rows_for(client, 999, "admin")
    assert len(admin_a) == len(admin_b)


def test_no_duplicate_budget_progress_route():
    paths = [getattr(r, "path", "") for r in app.routes]
    assert paths.count("/analytics/budget-progress") == 1, \
        "duplicate /analytics/budget-progress route ? startup will shadow one"
