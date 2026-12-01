"""Tests for EarningService (Phase B.1). Direct service-level, no HTTP."""

import pytest

from backend.db import get_conn, init_schema
from backend.services import earning_service as es_mod
from backend.services.earning_service import EarningService


@pytest.fixture(autouse=True)
def reset_undo_stacks():
    """Module-level stacks are shared across instances; clear before each test."""
    es_mod.GLOBAL_EARNING_UNDO_STACK._a.clear()
    es_mod.GLOBAL_EARNING_REDO_STACK._a.clear()
    yield


@pytest.fixture
def conn():
    init_schema()
    # This file is collected alphabetically before test_user_scoping.py, which
    # is the only other test file that triggers app startup seeding via
    # TestClient. On a clean DB the users table would be empty here, so seed
    # explicitly. seed(force=True) is idempotent enough for our purposes: it
    # only wipes+reseeds, and by running first in the suite nothing else has
    # added data yet.
    from backend.db import get_conn as _gc
    from backend.seed import seed as _seed
    _probe = _gc()
    try:
        _n = _probe.execute(
            "SELECT COUNT(*) AS c FROM users WHERE role='user'"
        ).fetchone()["c"]
    finally:
        _probe.close()
    if _n < 2:
        _seed(force=True)

    c = get_conn()
    yield c
    c.rollback()
    c.close()


@pytest.fixture
def svc(conn):
    return EarningService(conn)


@pytest.fixture
def two_users(conn):
    rows = [dict(r) for r in conn.execute(
        "SELECT id, username FROM users WHERE role='user' ORDER BY id"
    ).fetchall()]
    assert len(rows) >= 2, "seed must create at least two user-role accounts"
    return rows[0]["id"], rows[1]["id"]


# ---------- schema ----------

def test_earnings_table_exists(conn):
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='earnings'"
    ).fetchone()
    assert row is not None


# ---------- CRUD ----------

def test_create_then_fetch(svc, two_users):
    u1, _ = two_users
    eid = svc.create({
        "amount_paise": 500000, "date": "2026-11-01",
        "source": "stipend", "description": "Monthly stipend", "user_id": u1,
    })
    assert eid > 0
    rows = svc._fetch_all(user_id=u1)
    assert any(r["id"] == eid and r["amount_paise"] == 500000 for r in rows)


def test_update(svc, two_users):
    u1, _ = two_users
    eid = svc.create({
        "amount_paise": 100, "date": "2026-11-01",
        "source": "gift", "description": "orig", "user_id": u1,
    })
    svc.update(eid, {"amount_paise": 999, "description": "updated"})
    row = next(r for r in svc._fetch_all(user_id=u1) if r["id"] == eid)
    assert row["amount_paise"] == 999
    assert row["description"] == "updated"


def test_delete(svc, two_users):
    u1, _ = two_users
    eid = svc.create({
        "amount_paise": 100, "date": "2026-11-01",
        "source": "gift", "user_id": u1,
    })
    svc.delete(eid)
    assert not any(r["id"] == eid for r in svc._fetch_all(user_id=u1))


# ---------- sorting ----------

def test_list_sorted_asc_by_amount(svc, two_users):
    u1, _ = two_users
    for amt in (300, 100, 200):
        svc.create({"amount_paise": amt, "date": "2026-11-01",
                    "source": "other", "user_id": u1})
    rows, stats, f, o = svc.list_sorted("amount_paise", "asc", "merge_sort", user_id=u1)
    amounts = [r["amount_paise"] for r in rows]
    assert amounts == sorted(amounts)
    assert f == "amount_paise" and o == "asc"
    assert stats["algorithm"] == "merge_sort"
    assert stats["comparisons"] > 0


def test_list_sorted_desc(svc, two_users):
    u1, _ = two_users
    for amt in (300, 100, 200):
        svc.create({"amount_paise": amt, "date": "2026-11-01",
                    "source": "other", "user_id": u1})
    rows, _, _, o = svc.list_sorted("amount_paise", "desc", "quick_sort", user_id=u1)
    amounts = [r["amount_paise"] for r in rows]
    assert amounts == sorted(amounts, reverse=True)
    assert o == "desc"


# ---------- range search ----------

def test_search_range_inclusive_bounds(svc, two_users):
    u1, _ = two_users
    for d, amt in [("2026-11-01", 100), ("2026-11-15", 200), ("2026-11-30", 300)]:
        svc.create({"amount_paise": amt, "date": d,
                    "source": "gift", "description": d, "user_id": u1})
    rows, _ = svc.search_range("2026-11-10", "2026-11-20", user_id=u1)
    dates = {r["date"] for r in rows}
    assert dates == {"2026-11-15"}


# ---------- user scoping ----------

def test_user_scoping(svc, two_users):
    u1, u2 = two_users
    svc.create({"amount_paise": 111, "date": "2026-11-01",
                "source": "gift", "user_id": u1})
    svc.create({"amount_paise": 222, "date": "2026-11-01",
                "source": "gift", "user_id": u2})
    r1 = svc._fetch_all(user_id=u1)
    r2 = svc._fetch_all(user_id=u2)
    assert any(r["amount_paise"] == 111 for r in r1)
    assert not any(r["amount_paise"] == 111 for r in r2)
    assert any(r["amount_paise"] == 222 for r in r2)
    assert not any(r["amount_paise"] == 222 for r in r1)


# ---------- undo / redo ----------

def test_undo_redo_create(svc, two_users):
    u1, _ = two_users
    eid = svc.create({"amount_paise": 100, "date": "2026-11-01",
                      "source": "gift", "user_id": u1})
    assert svc.undo_redo_status()["undo_available"] is True

    svc.undo()
    assert not any(r["id"] == eid for r in svc._fetch_all(user_id=u1))

    svc.redo()
    assert any(r["id"] == eid for r in svc._fetch_all(user_id=u1))


def test_delete_undo_restores_exact_row(svc, two_users):
    u1, _ = two_users
    eid = svc.create({"amount_paise": 500, "date": "2026-11-05",
                      "source": "freelance", "description": "invoice #7",
                      "user_id": u1})
    svc.delete(eid)
    assert not any(r["id"] == eid for r in svc._fetch_all(user_id=u1))

    svc.undo()
    restored = [r for r in svc._fetch_all(user_id=u1) if r["id"] == eid]
    assert len(restored) == 1
    assert restored[0]["amount_paise"] == 500
    assert restored[0]["description"] == "invoice #7"
    assert restored[0]["source"] == "freelance"


def test_undo_stacks_are_isolated_from_expenses():
    """Earning undo must not touch expense stacks (and vice versa)."""
    from backend.services import expense_service as xs
    assert xs.GLOBAL_UNDO_STACK is not es_mod.GLOBAL_EARNING_UNDO_STACK
    assert xs.GLOBAL_REDO_STACK is not es_mod.GLOBAL_EARNING_REDO_STACK
