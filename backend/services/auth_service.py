"""Auth Service for Login validation."""
import hashlib
from backend.db import get_conn

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def authenticate_user(username, password):
    conn = get_conn()
    try:
        hashed = hash_password(password)
        user = conn.execute(
            "SELECT id, username, role, is_blocked FROM users "
            "WHERE username = ? AND password_hash = ?",
            (username, hashed),
        ).fetchone()
        if not user:
            return None
        u = dict(user)
        if u["is_blocked"] == 1:
            raise ValueError("Account is blocked by admin")
        del u["is_blocked"]
        return u
    finally:
        conn.close()
