"""Seed generator with distinct user profiles."""
import hashlib
import random
from datetime import date, timedelta
from backend.db import get_conn, init_schema, is_empty

# SAME CATEGORIES (So sorting & analytics still work)
CATEGORIES = [
    ("Food & Mess", "#10b981", 450000),
    ("Chai & Snacks", "#f59e0b", 120000),
    ("Transport & Metro", "#3b82f6", 150000),
    ("Stationery & Xerox", "#8b5cf6", 80000),
    ("Mobile & Subscriptions", "#ec4899", 60000),
    ("Outings & Hangouts", "#f43f5e", 200000),
    ("Academics & Books", "#06b6d4", 150000),
    ("Miscellaneous", "#6b7280", 100000),
]

# ARJUN'S DATA (Foodie, Gamer, Outgoing)
ARJUN_ITEMS = [
    ("Zomato - Late Night Pizza", 35000, "Food & Mess"),
    ("Canteen Chicken Thali", 12000, "Food & Mess"),
    ("Tapri Cutting Chai", 1500, "Chai & Snacks"),
    ("Gaming Mouse (Logitech)", 250000, "Miscellaneous"),
    ("PVR Movie Ticket - Marvel", 35000, "Outings & Hangouts"),
    ("Rapido to Station", 8000, "Transport & Metro"),
    ("Spotify Premium", 5900, "Mobile & Subscriptions"),
]

# PRIYA'S DATA (Frugal, Studious, Homebody)
PRIYA_ITEMS = [
    ("Hostel Monthly Mess Token", 280000, "Food & Mess"),
    ("South Indian Dosa Breakfast", 5000, "Food & Mess"),
    ("Filter Coffee at Nescafe", 2500, "Chai & Snacks"),
    ("Cormen (CLRS) Textbook", 55000, "Academics & Books"),
    ("DAA Lab Manual Printout", 8500, "Stationery & Xerox"),
    ("PMPML Bus Pass", 65000, "Transport & Metro"),
    ("Netflix Share (Split)", 16000, "Mobile & Subscriptions"),
]

GOALS = [("Noise-cancelling headphones", 350000, 9), ("Study desk lamp", 120000, 7), ("Mechanical keyboard", 450000, 6)]
BILLS = [("Hostel rent", 450000, 5, 50000), ("Phone recharge", 29900, 3, 5000), ("Spotify premium", 11900, 7, 2000)]

USERS = [
    ("admin", "admin@123", "admin", "System Administrator", "https://api.dicebear.com/7.x/bottts/svg?seed=admin"),
    ("User_1", "User_1_1", "user", "Arjun, 3rd Year CS. Foodie, gamer, and tech enthusiast.", "https://api.dicebear.com/7.x/avataaars/svg?seed=Arjun"),
    ("User_2", "User_2_2", "user", "Priya, 2nd Year Mech. Frugal scholar saving for a bike.", "https://api.dicebear.com/7.x/avataaars/svg?seed=Priya"),
]

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def seed_users(conn) -> dict:
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users")
    user_ids = {}
    for name, pwd, role, bio, avatar in USERS:
        cursor.execute(
            "INSERT INTO users (username, password_hash, role, bio, avatar_url) VALUES (?, ?, ?, ?, ?)",
            (name, hash_password(pwd), role, bio, avatar),
        )
        user_ids[name] = cursor.lastrowid
    return user_ids

def _insert_categories(conn):
    for name, color, limit in CATEGORIES:
        conn.execute("INSERT OR IGNORE INTO categories (name, color, monthly_limit_paise) VALUES (?, ?, ?)", (name, color, limit))
    return {row["name"]: row["id"] for row in conn.execute("SELECT id, name FROM categories").fetchall()}

def _build_user_expenses(items, name_to_id, user_id, n, rng):
    now = date.today()
    rows = []
    for _ in range(n):
        days_ago = rng.randint(0, 75)
        exp_date = (now - timedelta(days=days_ago)).isoformat()
        desc, base_amt, cat = rng.choice(items)
        # Distinct price jitter so amounts aren't identical
        jitter = rng.randint(-10, 15)
        amt = max(1000, int(base_amt * (1 + jitter / 100.0)))
        
        rows.append({
            "amount_paise": amt, "date": exp_date, "category_id": name_to_id[cat],
            "description": desc, "payment_mode": rng.choice(["upi", "cash", "debit_card"]),
            "created_at": exp_date + "T12:00:00", "user_id": user_id
        })
    return rows

def seed(force: bool = False) -> int:
    init_schema()
    if not force and not is_empty(): return 0
    
    with get_conn() as conn:
        if force:
            for table in ["expenses", "categories", "goals", "bills", "action_log"]:
                conn.execute(f"DELETE FROM {table}")
        
        user_ids = seed_users(conn)
        name_to_id = _insert_categories(conn)
        
        # Use separate random generators to guarantee distinct patterns
        arjun_rng = random.Random(101)
        priya_rng = random.Random(202)
        
        rows = _build_user_expenses(ARJUN_ITEMS, name_to_id, user_ids["User_1"], n=105, rng=arjun_rng)
        rows += _build_user_expenses(PRIYA_ITEMS, name_to_id, user_ids["User_2"], n=85, rng=priya_rng)
        
        conn.executemany(
            "INSERT INTO expenses (amount_paise, date, category_id, description, payment_mode, created_at, user_id) "
            "VALUES (:amount_paise, :date, :category_id, :description, :payment_mode, :created_at, :user_id)", rows
        )
        
        conn.executemany("INSERT INTO goals (name, cost_paise, priority) VALUES (?, ?, ?)", GOALS)
        conn.executemany("INSERT INTO bills (name, amount_paise, deadline_day, penalty_paise) VALUES (?, ?, ?, ?)", BILLS)
    return len(rows)

def main():
    n = seed(force=True)
    print(f"Seeded {n} expenses with distinct user profiles.")

if __name__ == "__main__":
    main()
