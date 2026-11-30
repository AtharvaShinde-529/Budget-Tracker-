"""Seed generator for BudgetTracker.
Creates users (admin, User_1, User_2), categories, expenses, goals, and bills.
"""
import hashlib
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

STUDENT_ITEMS = {
    "Food & Mess": [
        ("Hostel Monthly Mess Token", 280000),
        ("Canteen Veg Thali", 8000),
        ("Canteen Egg Curry Meal", 9000),
        ("South Indian Dosa Breakfast", 5000),
        ("Paneer Fried Rice Dinner", 11000),
        ("Late Night Maggie with Cheese", 4500),
        ("College Canteen Samosa Pav", 2500),
    ],
    "Chai & Snacks": [
        ("Tapri Cutting Chai", 1500),
        ("Special Ginger Tea with Bun Maska", 3500),
        ("Filter Coffee at Nescafe Kiosk", 2500),
        ("Evening Cold Coffee", 4000),
        ("Samosa with Friends", 3000),
        ("Vada Pav at Campus Gate", 2000),
    ],
    "Transport & Metro": [
        ("Metro Smart Card Recharge", 30000),
        ("Shared Auto to Pune Station", 4000),
        ("Auto from Campus to Hostel", 5000),
        ("Monthly PMPML City Bus Pass", 65000),
        ("Rapido Bike Ride to Test Center", 6500),
    ],
    "Stationery & Xerox": [
        ("Assignment Printouts (B&W)", 1200),
        ("DAA Lab Manual Binding", 8500),
        ("Classmates Spiral Notebook 6-Pack", 24000),
        ("Blue and Black Ballpoint Pens Pack", 10000),
        ("Engineering Drawing Sheets", 7000),
    ],
    "Mobile & Subscriptions": [
        ("Jio 84-Day 2GB/day Recharge", 71900),
        ("Spotify Premium Student Plan", 5900),
        ("YouTube Premium Family Share", 4500),
        ("Hostel Wi-Fi Shared Contribution", 25000),
    ],
    "Outings & Hangouts": [
        ("Weekend Movie Ticket at Inox", 24000),
        ("Post-Exam Biryani Party", 32000),
        ("Cafe Mocha & Brownie with Friends", 19500),
        ("Birthday Treat Contribution", 35000),
    ],
    "Academics & Books": [
        ("Cormen (CLRS) Second-hand Textbook", 45000),
        ("IEEE Student Membership", 110000),
        ("Graph Theory Reference Booklet", 18000),
    ],
    "Miscellaneous": [
        ("Hostel Laundry Service", 20000),
        ("Room Essentials & Detergent", 16000),
        ("Pharmacy Medicines for Flu", 14500),
    ],
}

GOALS = [
    ("Noise-cancelling headphones", 350000, 9),
    ("Study desk lamp", 120000, 7),
    ("Waterproof backpack", 250000, 8),
    ("Mechanical keyboard", 450000, 6),
    ("Running shoes", 300000, 8),
    ("Desk organiser", 80000, 4),
    ("Power bank 20000mAh", 180000, 7),
]

BILLS = [
    ("Hostel rent", 450000, 5, 50000),
    ("Phone recharge", 29900, 3, 5000),
    ("Spotify premium", 11900, 7, 2000),
    ("Netflix share", 16600, 10, 3000),
    ("Electricity share", 85000, 12, 10000),
    ("College exam fee", 120000, 15, 30000),
    ("Gym membership", 100000, 20, 15000),
    ("Book rental", 40000, 8, 4000),
]

USERS = [
    ("admin", "admin@123", "admin"),
    ("User_1", "User_1_1", "user"),
    ("User_2", "User_2_2", "user"),
]


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def seed_users(conn) -> dict:
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users")
    user_ids = {}
    for name, pwd, role in USERS:
        cursor.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (name, hash_password(pwd), role),
        )
        user_ids[name] = cursor.lastrowid
    return user_ids


def _insert_categories(conn):
    for name, color, limit in CATEGORIES:
        conn.execute(
            "INSERT OR IGNORE INTO categories (name, color, monthly_limit_paise) VALUES (?, ?, ?)",
            (name, color, limit),
        )
    return {
        row["name"]: row["id"]
        for row in conn.execute("SELECT id, name FROM categories").fetchall()
    }


def seed_goals_and_bills(conn):
    cursor = conn.cursor()
    if cursor.execute("SELECT COUNT(*) FROM goals").fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO goals (name, cost_paise, priority) VALUES (?, ?, ?)", GOALS
        )
    if cursor.execute("SELECT COUNT(*) FROM bills").fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO bills (name, amount_paise, deadline_day, penalty_paise) VALUES (?, ?, ?, ?)",
            BILLS,
        )


def _build_expenses(rng, name_to_id, user_ids, n=200, days_back=90):
    now = date.today()
    start = now - timedelta(days=days_back)
    payment_modes = ["upi", "upi", "upi", "cash", "cash", "debit_card"]
    cat_names = list(STUDENT_ITEMS.keys())
    user_choices = [user_ids["User_1"], user_ids["User_2"]]

    rows = []
    for _ in range(n):
        days_ago = rng.randint(0, days_back)
        exp_date = (start + timedelta(days=days_ago)).isoformat()
        cat_name = rng.choice(cat_names)
        item_desc, base_amount = rng.choice(STUDENT_ITEMS[cat_name])
        jitter = rng.randint(-15, 20)
        final_amount = max(1000, int(base_amount * (1 + jitter / 100.0)))
        mode = rng.choice(payment_modes)
        user_id = rng.choice(user_choices)
        rows.append({
            "amount_paise": final_amount,
            "date": exp_date,
            "category_id": name_to_id[cat_name],
            "description": item_desc,
            "payment_mode": mode,
            "created_at": exp_date + "T12:00:00",
            "user_id": user_id,
        })

    # Planted duplicates
    dup_days = [12, 25, 40]
    dup_items = [
        ("Chai & Snacks", "Tapri Cutting Chai", 1500),
        ("Food & Mess", "Canteen Veg Thali", 8000),
        ("Stationery & Xerox", "Assignment Printouts (B&W)", 1200),
    ]
    for day_offset, (cat, desc, amt) in zip(dup_days, dup_items):
        d = (now - timedelta(days=day_offset)).isoformat()
        for _ in range(2):
            rows.append({
                "amount_paise": amt,
                "date": d,
                "category_id": name_to_id[cat],
                "description": desc,
                "payment_mode": "upi",
                "created_at": d + "T12:00:00",
                "user_id": user_ids["User_1"],
            })

    # Planted outliers
    outliers = [
        (18, "Miscellaneous", "Laptop SSD & RAM Upgrade", 480000),
        (45, "Academics & Books", "Semester Backlog & Exam Registration", 350000),
        (60, "Outings & Hangouts", "Goa Vacation Advance Deposit", 520000),
        (5, "Academics & Books", "GATE Exam Prep Crash Course", 290000),
    ]
    for day_offset, cat, desc, amt in outliers:
        d = (now - timedelta(days=day_offset)).isoformat()
        rows.append({
            "amount_paise": amt,
            "date": d,
            "category_id": name_to_id[cat],
            "description": desc,
            "payment_mode": "debit_card",
            "created_at": d + "T12:00:00",
            "user_id": user_ids["User_2"],
        })

    return rows


def seed(force: bool = False) -> int:
    init_schema()
    if not force and not is_empty():
        return 0

    rng = random.Random(42)
    with get_conn() as conn:
        if force:
            conn.execute("DELETE FROM expenses")
            conn.execute("DELETE FROM categories")
            conn.execute("DELETE FROM goals")
            conn.execute("DELETE FROM bills")
            conn.execute("DELETE FROM action_log")

        user_ids = seed_users(conn)
        name_to_id = _insert_categories(conn)
        rows = _build_expenses(rng, name_to_id, user_ids, n=190, days_back=75)

        conn.executemany(
            "INSERT INTO expenses "
            "(amount_paise, date, category_id, description, payment_mode, created_at, user_id) "
            "VALUES (:amount_paise, :date, :category_id, :description, :payment_mode, :created_at, :user_id)",
            rows,
        )
        seed_goals_and_bills(conn)
    return len(rows)


def main():
    n = seed(force=True)
    print(f"Seeded {n} expenses.")


if __name__ == "__main__":
    main()
