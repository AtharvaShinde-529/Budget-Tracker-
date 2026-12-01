"""Auth Service for Login validation."""
from backend.db import get_conn
from backend.auth_utils import verify_password

def authenticate_user(username, password):
    conn = get_conn()
    try:
        user = conn.execute(
            "SELECT id, username, role, is_blocked, password_hash FROM users "
            "WHERE username = ?",
            (username,),
        ).fetchone()
        
        if not user:
            return None
            
        if not verify_password(password, user["password_hash"]):
            return None
            
        u = dict(user)
        if u["is_blocked"] == 1:
            raise ValueError("Account is blocked by admin")
            
        del u["is_blocked"]
        del u["password_hash"]
        return u
    finally:
        conn.close()
