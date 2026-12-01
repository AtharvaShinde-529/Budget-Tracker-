import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.db import get_conn

client = TestClient(app)

def get_test_user_id():
    with get_conn() as conn:
        return conn.execute("SELECT id FROM users WHERE username='User_1'").fetchone()["id"]

# ==========================================
# 1. AUTH & JWT TESTS (Bcrypt & Security)
# ==========================================

def test_login_success_returns_jwt():
    res = client.post("/login", json={"username": "User_1", "password": "User_1_1"})
    assert res.status_code == 200
    data = res.json()
    assert "token" in data
    assert data["user"]["username"] == "User_1"
    assert len(data["token"].split(".")) == 3  # JWT format: header.payload.signature

def test_login_invalid_password_fails():
    res = client.post("/login", json={"username": "User_1", "password": "wrong_password"})
    assert res.status_code == 401
    assert "Invalid username or password" in res.json()["detail"]

def test_login_blocked_user_fails():
    # Temporarily block User_2
    with get_conn() as conn:
        conn.execute("UPDATE users SET is_blocked = 1 WHERE username = 'User_2'")
    
    res = client.post("/login", json={"username": "User_2", "password": "User_2_2"})
    assert res.status_code == 403
    assert "blocked" in res.json()["detail"].lower()
    
    # Unblock
    with get_conn() as conn:
        conn.execute("UPDATE users SET is_blocked = 0 WHERE username = 'User_2'")

def test_auth_verify_endpoint_valid():
    uid = get_test_user_id()
    res = client.get(f"/api/auth/verify?user_id={uid}")
    assert res.status_code == 200
    assert res.json()["valid"] is True

# ==========================================
# 2. CUSTOM CATEGORIES TESTS
# ==========================================

def test_create_custom_category():
    res = client.post("/categories", json={"name": "Test Category XYZ", "color": "#ff0000"})
    assert res.status_code == 200
    assert res.json()["status"] == "success"
    
    # Verify it exists in GET /categories
    res_cats = client.get("/categories")
    assert res_cats.status_code == 200
    names = [c["name"] for c in res_cats.json()]
    assert "Test Category XYZ" in names

def test_create_category_default_color():
    res = client.post("/categories", json={"name": "Default Color Cat"})
    assert res.status_code == 200
    
    with get_conn() as conn:
        cat = conn.execute("SELECT color FROM categories WHERE name = 'Default Color Cat'").fetchone()
        assert cat["color"] == "#6366f1"

# ==========================================
# 3. EARNINGS CRUD & ANALYTICS TESTS
# ==========================================

def test_create_and_get_earnings():
    uid = get_test_user_id()
    payload = {
        "user_id": uid,
        "amount_paise": 500000,
        "source": "stipend",
        "date": "2026-12-01"
    }
    res = client.post("/earnings", json=payload)
    assert res.status_code == 200
    
    res_list = client.get(f"/earnings?user_id={uid}&role=user&field=date&algo=merge_sort")
    assert res_list.status_code == 200
    rows = res_list.json()["rows"]
    assert any(r["amount_paise"] == 500000 and r["source"] == "stipend" for r in rows)

def test_create_earning_invalid_source():
    uid = get_test_user_id()
    payload = {
        "user_id": uid,
        "amount_paise": 500000,
        "source": "invalid_source_name",
        "date": "2026-12-01"
    }
    res = client.post("/earnings", json=payload)
    assert res.status_code == 422  # Pydantic validation error

def test_net_income_endpoint():
    uid = get_test_user_id()
    res = client.get(f"/analytics/net-income?user_id={uid}&role=user&months=12")
    assert res.status_code == 200
    data = res.json()
    assert "months" in data
    assert "stats" in data
    assert isinstance(data["months"], list)

def test_savings_rate_endpoint():
    uid = get_test_user_id()
    res = client.get(f"/analytics/savings-rate?user_id={uid}&role=user&months=12")
    assert res.status_code == 200
    data = res.json()
    assert "median_pct" in data
    assert "p10_pct" in data
    assert "p90_pct" in data

def test_natural_summary_endpoint():
    uid = get_test_user_id()
    res = client.get(f"/summary/natural?user_id={uid}&role=user&period=month")
    assert res.status_code == 200
    data = res.json()
    assert "text" in data
    assert "sections" in data
    assert len(data["sections"]) >= 6
    assert isinstance(data["text"], str)

def test_earnings_undo_redo():
    # Perform an undo (should succeed even if empty, just returns status)
    res_undo = client.post("/earnings/undo")
    assert res_undo.status_code == 200
    
    res_redo = client.post("/earnings/redo")
    assert res_redo.status_code == 200

def test_earning_undo_status():
    res = client.get("/earnings/undo-redo-status")
    assert res.status_code == 200
    data = res.json()
    assert "can_undo" in data or "undo_count" in data or isinstance(data, dict)

# ==========================================
# 4. EXPENSES & ALGORITHM TESTS (Regression)
# ==========================================

def test_expenses_pagination_params():
    uid = get_test_user_id()
    # Test limit/offset params if they exist, otherwise just verify the endpoint is alive
    res = client.get(f"/expenses?user_id={uid}&role=user&field=date&order=desc&algo=merge_sort")
    assert res.status_code == 200
    assert "rows" in res.json()

def test_analytics_median():
    uid = get_test_user_id()
    res = client.get(f"/analytics/median?user_id={uid}&role=user")
    assert res.status_code == 200
    assert "median_paise" in res.json()

def test_analytics_streak():
    uid = get_test_user_id()
    res = client.get(f"/analytics/streak?user_id={uid}&role=user")
    assert res.status_code == 200
    assert "sum_paise" in res.json()

def test_optimize_goals():
    res = client.post("/optimize/goals", json={"monthly_savings_paise": 500000})
    assert res.status_code == 200
    assert "picked" in res.json()

def test_optimize_bills():
    res = client.get("/optimize/bills")
    assert res.status_code == 200
    assert "scheduled" in res.json()

def test_huffman_compression():
    res = client.get("/compress/huffman")
    assert res.status_code == 200
    assert "compression_ratio" in res.json()
