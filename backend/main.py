"""FastAPI entrypoint. Wires CRUD routes to ExpenseService, serves the UI shell."""

from contextlib import contextmanager
from typing import Literal
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend import registry
from backend.db import get_conn, init_schema, is_empty
from backend.models import (
    CategoryOut, ExpenseCreate, ExpenseUpdate, ExpenseOut,
    MutationResult, SearchResult, SortResult, UndoRedoStatus,
    EarningCreate, EarningUpdate, EarningSortResult, EarningsSearchResult,
)
from backend.seed import seed
from backend.services.auth_service import authenticate_user
from backend.auth_utils import create_access_token
from backend.services.earning_service import EarningService
from backend.services.expense_service import ExpenseService
from backend.services.net_analytics_service import NetAnalyticsService
from backend.services.summary_service import SummaryService

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"

app = FastAPI(title="BudgetTracker - DAA Project", version="0.2.0")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

BENCHMARKS_DIR = Path(__file__).resolve().parents[1] / "benchmarks" / "results"
if BENCHMARKS_DIR.exists():
    app.mount("/benchmarks/results", StaticFiles(directory=str(BENCHMARKS_DIR)), name="benchmark_results")



@app.on_event("startup")
def _startup():
    init_schema()
    if is_empty():
        n = seed(force=True)
        print(f"[startup] seeded {n} expenses")


@contextmanager
def service():
    conn = get_conn()
    try:
        svc = ExpenseService(conn)
        yield svc
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def earnings_service():
    conn = get_conn()
    try:
        svc = EarningService(conn)
        yield svc
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------- meta ----------


@app.get("/")
def root():
    return FileResponse(str(FRONTEND_DIR / "index.html"))

@app.get("/login-page")
def login_page():
    return FileResponse(str(FRONTEND_DIR / "login.html"))


@app.get("/earnings-ui")
def earnings_ui_page():
    return FileResponse(str(FRONTEND_DIR / "earnings.html"))


@app.get("/admin")
def admin_page():
    return FileResponse(str(FRONTEND_DIR / "admin.html"))

@app.get("/app")
def app_page():
    return FileResponse(str(FRONTEND_DIR / "app.html"))

@app.get("/earnings-page")
def earnings_page():
    return FileResponse("frontend/earnings.html")


@app.get("/admin/summary")
def admin_summary():
    conn = get_conn()
    try:
        # Platform-wide totals
        totals = conn.execute("SELECT SUM(amount_paise) as total_p, COUNT(*) as total_c FROM expenses").fetchone()
        
        # Per-user breakdown
        user_stats = conn.execute("""
            SELECT u.id, u.username, u.role, 
                   COALESCE(SUM(e.amount_paise), 0) as total_paise,
                   COUNT(e.id) as expense_count
            FROM users u
            LEFT JOIN expenses e ON u.id = e.user_id
            GROUP BY u.id
        """).fetchall()
        
        return {
            "platform_total_paise": totals["total_p"] or 0,
            "platform_total_count": totals["total_c"] or 0,
            "users": [dict(u) for u in user_stats]
        }
    finally:
        conn.close()


@app.get("/admin/users")
def admin_get_users():
    conn = get_conn()
    try:
        users = conn.execute("""
            SELECT u.id, u.username, u.role, u.is_blocked,
                   COALESCE(SUM(e.amount_paise), 0) as total_spend,
                   COUNT(e.id) as tx_count
            FROM users u
            LEFT JOIN expenses e ON u.id = e.user_id
            GROUP BY u.id
        """).fetchall()
        return [dict(u) for u in users]
    finally:
        conn.close()

@app.post("/admin/users/{user_id}/toggle-block")
def admin_toggle_block(user_id: int):
    conn = get_conn()
    try:
        user = conn.execute("SELECT role, is_blocked FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user: raise HTTPException(404, "User not found")
        if user["role"] == "admin": raise HTTPException(400, "Cannot block an admin")
        
        new_status = 0 if user["is_blocked"] == 1 else 1
        conn.execute("UPDATE users SET is_blocked = ? WHERE id = ?", (new_status, user_id))
        conn.commit()
        return {"status": "success", "is_blocked": new_status}
    finally:
        conn.close()


@app.get("/api/settings/profile")
def get_profile(user_id: int = Query(...)):
    conn = get_conn()
    try:
        u = conn.execute("SELECT id, username, role, bio, avatar_url FROM users WHERE id=?", (user_id,)).fetchone()
        if not u: raise HTTPException(404, "User not found")
        return dict(u)
    finally: conn.close()

@app.put("/api/settings/profile")
def update_profile(body: dict):
    conn = get_conn()
    try:
        conn.execute("UPDATE users SET bio=?, avatar_url=? WHERE id=?", (body["bio"], body["avatar_url"], body["user_id"]))
        conn.commit()
        return {"status": "success"}
    finally: conn.close()

@app.put("/api/settings/password")
def update_password(body: dict):
    from backend.services.auth_service import hash_password
    conn = get_conn()
    try:
        # Verify old password
        u = conn.execute("SELECT id FROM users WHERE id=? AND password_hash=?", (body["user_id"], hash_password(body["old_password"]))).fetchone()
        if not u: raise HTTPException(401, "Incorrect current password")
        conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(body["new_password"]), body["user_id"]))
        conn.commit()
        return {"status": "success"}
    finally: conn.close()

@app.delete("/api/settings/account")
def delete_account(user_id: int = Query(...)):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM expenses WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        conn.commit()
        return {"status": "success"}
    finally: conn.close()


@app.get("/api/auth/verify")
def verify_session(user_id: int = Query(...)):
    conn = get_conn()
    try:
        row = conn.execute("SELECT id, username, role, is_blocked FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            return {"valid": False, "reason": "user_not_found"}
        if row["is_blocked"] == 1:
            return {"valid": False, "reason": "account_blocked"}
        return {"valid": True, "user": {"id": row["id"], "username": row["username"], "role": row["role"]}}
    finally:
        conn.close()

@app.post("/login")
def login(body: dict):
    try:
        user = authenticate_user(body.get("username"), body.get("password"))
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_access_token(user["id"], user["username"], user["role"])
    return {"status": "success", "token": token, "user": user}

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/registry")
def get_registry():
    return registry.REGISTRY


# ---------- categories ----------

@app.get("/categories", response_model=list[CategoryOut])
def list_categories():
    with service() as svc:
        return svc.list_categories()


# ---------- expenses: list + sort ----------



@app.get("/expenses", response_model=SortResult)
def list_expenses(
    user_id: int = Query(None),
    role: str = Query("user"),
    field: str = "date",
    order: str = "asc",
    algo: str = "merge_sort",
):
    if field not in {"date", "amount_paise", "category_name", "description"}:
        raise HTTPException(400, f"bad field: {field}")
    if order not in {"asc", "desc"}:
        raise HTTPException(400, f"bad order: {order}")
    try:
        with service() as svc:
            rows, stats, f, o = svc.list_sorted(field, order, algo, user_id=user_id if role != "admin" else None)
            return {"rows": rows, "stats": stats, "field": f, "order": o}
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------- expenses: range search ----------

@app.get("/expenses/search", response_model=SearchResult)
def search_expenses(
    from_date: str | None = None,
    to_date: str | None = None,
    q: str = "",
    user_id: int = Query(None),
    role: str = Query("user"),
):
    with service() as svc:
        rows, cmp_count = svc.search_range(
            from_date, to_date, q,
            user_id=user_id if role != "admin" else None,
        )
        return {
            "rows": rows,
            "binary_search_comparisons": cmp_count,
            "total_count": len(rows),
        }


# ---------- expenses: create / update / delete ----------

@app.post("/expenses", response_model=MutationResult)
def create_expense(payload: ExpenseCreate):
    with service() as svc:
        new_id = svc.create(payload.model_dump())
        return {
            "id": new_id,
            "status": "created",
            "undo_redo": svc.undo_redo_status(),
        }


@app.patch("/expenses/{expense_id}", response_model=MutationResult)
def update_expense(expense_id: int, payload: ExpenseUpdate):
    with service() as svc:
        try:
            svc.update(expense_id, payload.model_dump(exclude_none=True))
        except ValueError as e:
            raise HTTPException(404, str(e))
        return {"id": expense_id, "status": "updated", "undo_redo": svc.undo_redo_status()}


@app.delete("/expenses/{expense_id}", response_model=MutationResult)
def delete_expense(expense_id: int):
    with service() as svc:
        try:
            svc.delete(expense_id)
        except ValueError as e:
            raise HTTPException(404, str(e))
        return {"id": expense_id, "status": "deleted", "undo_redo": svc.undo_redo_status()}


# ---------- undo / redo ----------

@app.post("/undo", response_model=UndoRedoStatus)
def undo():
    with service() as svc:
        try:
            svc.undo()
        except ValueError as e:
            raise HTTPException(400, str(e))
        return svc.undo_redo_status()


@app.post("/redo", response_model=UndoRedoStatus)
def redo():
    with service() as svc:
        try:
            svc.redo()
        except ValueError as e:
            raise HTTPException(400, str(e))
        return svc.undo_redo_status()


@app.get("/undo-redo-status", response_model=UndoRedoStatus)
def undo_redo_status():
    with service() as svc:
        return svc.undo_redo_status()


# ---------- earnings (Phase B.2) ----------

@app.get("/earnings", response_model=EarningSortResult)
def list_earnings(
    user_id: int = Query(None),
    role: str = Query("user"),
    field: str = "date",
    order: str = "asc",
    algo: str = "merge_sort",
):
    if field not in {"date", "amount_paise", "source", "description"}:
        raise HTTPException(400, f"bad field: {field}")
    if order not in {"asc", "desc"}:
        raise HTTPException(400, f"bad order: {order}")
    try:
        with earnings_service() as svc:
            rows, stats, f, o = svc.list_sorted(
                field, order, algo,
                user_id=user_id if role != "admin" else None,
            )
            return {"rows": rows, "stats": stats, "field": f, "order": o}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/earnings/search", response_model=EarningsSearchResult)
def search_earnings(
    from_date: str | None = None,
    to_date: str | None = None,
    q: str = "",
    user_id: int = Query(None),
    role: str = Query("user"),
):
    with earnings_service() as svc:
        rows, cmp_count = svc.search_range(
            from_date, to_date, q,
            user_id=user_id if role != "admin" else None,
        )
        return {
            "rows": rows,
            "binary_search_comparisons": cmp_count,
            "total_count": len(rows),
        }


@app.post("/earnings", response_model=MutationResult)
def create_earning(payload: EarningCreate):
    with earnings_service() as svc:
        new_id = svc.create(payload.model_dump())
        return {
            "id": new_id,
            "status": "created",
            "undo_redo": svc.undo_redo_status(),
        }


@app.patch("/earnings/{earning_id}", response_model=MutationResult)
def update_earning(earning_id: int, payload: EarningUpdate):
    with earnings_service() as svc:
        try:
            svc.update(earning_id, payload.model_dump(exclude_none=True))
        except ValueError as e:
            raise HTTPException(404, str(e))
        return {
            "id": earning_id,
            "status": "updated",
            "undo_redo": svc.undo_redo_status(),
        }


@app.delete("/earnings/{earning_id}", response_model=MutationResult)
def delete_earning(earning_id: int):
    with earnings_service() as svc:
        try:
            svc.delete(earning_id)
        except ValueError as e:
            raise HTTPException(404, str(e))
        return {
            "id": earning_id,
            "status": "deleted",
            "undo_redo": svc.undo_redo_status(),
        }


@app.post("/earnings/undo", response_model=UndoRedoStatus)
def undo_earning():
    with earnings_service() as svc:
        try:
            svc.undo()
        except ValueError as e:
            raise HTTPException(400, str(e))
        return svc.undo_redo_status()


@app.post("/earnings/redo", response_model=UndoRedoStatus)
def redo_earning():
    with earnings_service() as svc:
        try:
            svc.redo()
        except ValueError as e:
            raise HTTPException(400, str(e))
        return svc.undo_redo_status()


@app.get("/earnings/undo-redo-status", response_model=UndoRedoStatus)
def earning_undo_redo_status():
    with earnings_service() as svc:
        return svc.undo_redo_status()


# ---------- autocomplete ----------

@app.get("/autocomplete")
def autocomplete(q: str = "", limit: int = 8):
    if not q:
        return {"suggestions": []}
    with service() as svc:
        return {"suggestions": svc.autocomplete(q, limit=limit)}


# ---------- UI ----------

@app.get("/favicon.ico")
def favicon():
    return FileResponse(str(FRONTEND_DIR / "assets" / "favicon.ico")) if (FRONTEND_DIR / "assets" / "favicon.ico").exists() else FileResponse(str(FRONTEND_DIR / "index.html"))





# ---------- analytics (D&C + order statistics) ----------
from backend.services.analytics_service import AnalyticsService

@contextmanager
def analytics():
    conn = get_conn()
    try:
        svc = AnalyticsService(conn)
        yield svc
        conn.commit()
    finally:
        conn.close()


@contextmanager
def net_analytics():
    conn = get_conn()
    try:
        svc = NetAnalyticsService(conn)
        yield svc
        conn.commit()
    finally:
        conn.close()


@contextmanager
def summary_service():
    conn = get_conn()
    try:
        # AnalyticsService is already imported above, before analytics()
        svc = SummaryService(conn, AnalyticsService(conn), NetAnalyticsService(conn))
        yield svc
        conn.commit()
    finally:
        conn.close()


@app.get("/analytics/summary")
def analytics_summary(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.summary(user_id=user_id if role != "admin" else None)

@app.get("/analytics/median")
def analytics_median(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.median_expense(user_id=user_id if role != "admin" else None)

@app.get("/analytics/percentile")
def analytics_percentile(p: float = 90.0, user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.percentile(p, user_id=user_id if role != "admin" else None)

@app.get("/analytics/top-k")
def analytics_top_k(k: int = 5, user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.top_k(k, user_id=user_id if role != "admin" else None)

@app.get("/analytics/outliers")
def analytics_outliers(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.outliers(user_id=user_id if role != "admin" else None)

@app.get("/analytics/streak")
def analytics_streak(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.worst_streak(user_id=user_id if role != "admin" else None)

@app.get("/analytics/inversions")
def analytics_inversions(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.inversions(user_id=user_id if role != "admin" else None)

@app.get("/analytics/dominant-category")
def analytics_dominant_category(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.dominant_category(user_id=user_id if role != "admin" else None)

@app.get("/analytics/duplicates")
def analytics_duplicates(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.duplicates(user_id=user_id if role != "admin" else None)

@app.get("/analytics/category-totals")
def analytics_category_totals(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.category_totals(user_id=user_id if role != "admin" else None)

@app.get("/analytics/daily-spend")
def analytics_daily_spend(days: int = 30, user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.daily_spend(user_id=user_id if role != "admin" else None, days=days)

@app.get("/analytics/budget-progress")
def analytics_budget_progress(user_id: int = Query(None), role: str = Query("user")):
    with analytics() as s:
        return s.budget_progress(user_id=user_id if role != "admin" else None)


# ---------- net analytics (Phase B.3) ----------

@app.get("/analytics/net-income")
def analytics_net_income(
    user_id: int = Query(None),
    role: str = Query("user"),
    months: int = Query(12, ge=1, le=60),
):
    with net_analytics() as s:
        return s.net_income(
            user_id=user_id if role != "admin" else None,
            months=months,
        )


@app.get("/analytics/savings-rate")
def analytics_savings_rate(
    user_id: int = Query(None),
    role: str = Query("user"),
    months: int = Query(12, ge=1, le=60),
):
    with net_analytics() as s:
        return s.savings_rate(
            user_id=user_id if role != "admin" else None,
            months=months,
        )


# ---------- natural-language summary (Phase B.4) ----------

@app.get("/summary/natural")
def natural_summary(
    user_id: int = Query(None),
    role: str = Query("user"),
    period: Literal["month", "quarter", "year"] = Query("month"),
):
    with summary_service() as s:
        return s.natural(
            user_id=user_id if role != "admin" else None,
            period=period,
        )


# ---------- optimiser (greedy + huffman) ----------

from backend.services import budget_service, settlement_service


@app.post("/optimize/goals")
def optimize_goals(body: dict):
    try:
        amount = int(body.get("monthly_savings_paise", 0))
    except (TypeError, ValueError):
        raise HTTPException(400, "monthly_savings_paise must be an integer")
    conn = get_conn()
    try:
        return budget_service.optimize_goals(conn, amount)
    finally:
        conn.close()


@app.get("/optimize/bills")
def optimize_bills():
    conn = get_conn()
    try:
        return budget_service.schedule_bills(conn)
    finally:
        conn.close()


@app.post("/optimize/change")
def optimize_change(body: dict):
    try:
        amount = int(body.get("amount_paise", 0))
    except (TypeError, ValueError):
        raise HTTPException(400, "amount_paise must be an integer")
    if amount < 0:
        raise HTTPException(400, "amount_paise must be non-negative")
    return budget_service.breakdown_cash(amount)


@app.get("/optimize/shifts")
def optimize_shifts():
    return budget_service.schedule_shifts()


@app.get("/settle")
def settle():
    return settlement_service.settle()


@app.get("/compress/huffman")
def compress_huffman():
    conn = get_conn()
    try:
        return budget_service.compress_expense_log(conn)
    finally:
        conn.close()


# ---------- foundations lab (adversary + master theorem) ----------

from backend.algorithms import foundations
from backend import coverage as coverage_module


@app.get("/lab/adversary")
def lab_adversary(n: int = 4):
    if n < 2 or n > 7:
        raise HTTPException(400, "n must be between 2 and 7 (factorial explodes)")
    return foundations.adversary_sorting_lab(n)


@app.get("/lab/master-theorem")
def lab_master_theorem(a: int, b: int, d: float):
    try:
        return foundations.master_theorem(a, b, d)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/lab/presets")
def lab_presets():
    return foundations.PRESET_RECURRENCES


@app.get("/coverage")
def coverage():
    return {
        "summary": coverage_module.coverage_summary(),
        "rows": coverage_module.COVERAGE,
    }


@app.post("/categories")
def create_category(body: dict):
    from backend.db import get_conn
    conn = get_conn()
    try:
        color = body.get("color", "#6366f1")
        conn.execute(
            "INSERT INTO categories (name, color, monthly_limit_paise) VALUES (?, ?, 0)",
            (body.get("name"), color)
        )
        conn.commit()
        return {"status": "success"}
    finally:
        conn.close()
