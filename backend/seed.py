"""Seed with distinct user profiles and clear spending differences."""
import bcrypt
import random
from datetime import date, timedelta
from backend.db import get_conn, init_schema, is_empty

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

# ARJUN ??? high spender, frequent outings, gadgets (~3x Priya)
ARJUN_ITEMS = [
    ("Zomato Late Night Pizza",      35000, "Food & Mess"),
    ("Canteen Chicken Thali",        12000, "Food & Mess"),
    ("Dominos Weekend Party",        45000, "Food & Mess"),
    ("Tapri Cutting Chai",            1500, "Chai & Snacks"),
    ("Starbucks Cold Brew",           28000, "Chai & Snacks"),
    ("Gaming Mouse (Logitech)",     250000, "Miscellaneous"),
    ("Steam Game Purchase",          120000, "Miscellaneous"),
    ("PVR Movie Ticket",             35000, "Outings & Hangouts"),
    ("Weekend Goa Trip Share",      450000, "Outings & Hangouts"),
    ("Rapido to Station",             8000, "Transport & Metro"),
    ("Ola to College Fest",          18000, "Transport & Metro"),
    ("Spotify Premium",               5900, "Mobile & Subscriptions"),
    ("Netflix + Prime Bundle",        25000, "Mobile & Subscriptions"),
]

# PRIYA ??? frugal, studious, low outings (~1x baseline)
PRIYA_ITEMS = [
    ("Hostel Monthly Mess Token",   280000, "Food & Mess"),
    ("South Indian Dosa Breakfast",   5000, "Food & Mess"),
    ("Filter Coffee at Nescafe",      2500, "Chai & Snacks"),
    ("Cormen (CLRS) Textbook",        55000, "Academics & Books"),
    ("IEEE Student Membership",      110000, "Academics & Books"),
    ("DAA Lab Manual Printout",        8500, "Stationery & Xerox"),
    ("Assignment Printouts (B&W)",     1200, "Stationery & Xerox"),
    ("PMPML Bus Pass",                65000, "Transport & Metro"),
    ("Netflix Share Split",           16000, "Mobile & Subscriptions"),
    ("Hostel Laundry",                20000, "Miscellaneous"),
]

GOALS = [("Noise-cancelling headphones", 350000, 9), ("Study desk lamp", 120000, 7), ("Mechanical keyboard", 450000, 6)]
BILLS = [("Hostel rent", 450000, 5, 50000), ("Phone recharge", 29900, 3, 5000), ("Spotify premium", 11900, 7, 2000)]

USERS = [
    ("admin",  "admin@123", "admin", "System Administrator", "https://api.dicebear.com/7.x/bottts/svg?seed=admin"),
    ("User_1", "User_1_1",  "user",  "Arjun, 3rd Year CS. Foodie, gamer, tech enthusiast.", "https://api.dicebear.com/7.x/avataaars/svg?seed=Arjun"),
    ("User_2", "User_2_2",  "user",  "Priya, 2nd Year Mech. Frugal scholar saving for a bike.", "https://api.dicebear.com/7.x/avataaars/svg?seed=Priya"),
]

def hash_password(p): 
    return bcrypt.hashpw(p.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def seed_users(conn):
    cur = conn.cursor()
    cur.execute("DELETE FROM users")
    ids = {}
    for name, pwd, role, bio, avatar in USERS:
        cur.execute(
            "INSERT INTO users (username, password_hash, role, bio, avatar_url) VALUES (?, ?, ?, ?, ?)",
            (name, hash_password(pwd), role, bio, avatar),
        )
        ids[name] = cur.lastrowid
    return ids

def _insert_categories(conn):
    for name, color, limit in CATEGORIES:
        conn.execute("INSERT OR IGNORE INTO categories (name, color, monthly_limit_paise) VALUES (?, ?, ?)", (name, color, limit))
    return {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM categories").fetchall()}

def _build(items, name_to_id, uid, n, rng, amount_mult=1.0):
    now = date.today()
    rows = []
    for _ in range(n):
        days_ago = rng.randint(0, 75)
        exp_date = (now - timedelta(days=days_ago)).isoformat()
        desc, base, cat = rng.choice(items)
        jitter = rng.uniform(0.90, 1.15)
        amt = max(100, int(base * jitter * amount_mult))
        rows.append({
            "amount_paise": amt, "date": exp_date, "category_id": name_to_id[cat],
            "description": desc, "payment_mode": rng.choice(["upi", "cash", "card"]),
            "created_at": exp_date + "T12:00:00", "user_id": uid,
        })
    return rows

def seed(force=False):
    init_schema()
    if not force and not is_empty():
        return 0
    with get_conn() as conn:
        if force:
            # Delete in FK-safe order. earnings and expenses both reference
            # users (which seed_users below re-inserts), so they must go
            # first. Missing "earnings" here previously tripped
            # FOREIGN KEY constraint failures as soon as any earning existed.
            for t in ["earnings", "expenses", "categories", "goals", "bills", "action_log"]:
                conn.execute(f"DELETE FROM {t}")
        ids = seed_users(conn)
        name_to_id = _insert_categories(conn)
        arjun_rng = random.Random(101)
        priya_rng = random.Random(202)
        rows = _build(ARJUN_ITEMS, name_to_id, ids["User_1"], n=140, rng=arjun_rng, amount_mult=1.4)
        rows += _build(PRIYA_ITEMS, name_to_id, ids["User_2"], n=70,  rng=priya_rng, amount_mult=0.6)
        conn.executemany(
            "INSERT INTO expenses "
            "(amount_paise, date, category_id, description, payment_mode, created_at, user_id) "
            "VALUES (:amount_paise, :date, :category_id, :description, :payment_mode, :created_at, :user_id)",
            rows,
        )
        conn.executemany("INSERT INTO goals (name, cost_paise, priority) VALUES (?, ?, ?)", GOALS)
        conn.executemany("INSERT INTO bills (name, amount_paise, deadline_day, penalty_paise) VALUES (?, ?, ?, ?)", BILLS)
    return len(rows)

def main():
    n = seed(force=True)
    print(f"Seeded {n} expenses with distinct user profiles.")

if __name__ == "__main__":
    main()
