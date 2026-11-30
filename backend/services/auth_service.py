"""Auth Service for Login validation."""
import hashlib
from backend.db import get_conn

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def authenticate_user(username, password):
    conn = get_conn()
    hashed = hash_password(password)
    user = conn.execute(
        "SELECT id, username, role, is_blocked FROM users WHERE username = ? AND password_hash = ?",
        (username, hashed)
    ).fetchone()
    conn.close()
    return dict(user) if user else None
