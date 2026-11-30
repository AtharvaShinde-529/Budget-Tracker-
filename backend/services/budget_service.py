"""Budget optimiser service: fetches goals/bills from DB and runs greedy algorithms."""
from backend.algorithms import greedy, huffman

def get_goals(conn):
    rows = conn.execute("SELECT name, cost_paise AS weight_paise, priority AS value FROM goals").fetchall()
    return [dict(r) for r in rows]

def get_bills(conn):
    rows = conn.execute("SELECT name, amount_paise, deadline_day, penalty_paise FROM bills").fetchall()
    return [dict(r) for r in rows]

def optimize_goals(conn, monthly_savings_paise):
    goals = get_goals(conn)
    picked, stats = greedy.fractional_knapsack(goals, monthly_savings_paise)
    total_value = sum(p["value_taken"] for p in picked)
    total_spent = sum(p["weight_taken_paise"] for p in picked)
    return {
        "picked": picked, "total_value": round(total_value, 2),
        "total_spent_paise": total_spent, "monthly_savings_paise": monthly_savings_paise,
        "stats": stats.as_dict(),
    }

def schedule_bills(conn):
    bills = get_bills(conn)
    scheduled, stats = greedy.job_sequencing_with_deadlines(bills)
    scheduled_names = {s["name"] for s in scheduled}
    total_penalty_saved = sum(s["penalty_paise"] for s in scheduled)
    total_penalty_possible = sum(b["penalty_paise"] for b in bills)
    skipped = [b for b in bills if b["name"] not in scheduled_names]
    return {
        "scheduled": scheduled, "skipped": skipped,
        "penalty_saved_paise": total_penalty_saved, "penalty_possible_paise": total_penalty_possible,
        "stats": stats.as_dict(),
    }

def breakdown_cash(amount_paise):
    breakdown, stats = greedy.coin_change_greedy(amount_paise)
    as_list = [{"denomination_paise": d, "denomination_rupees": d / 100.0, "count": c} for d, c in breakdown.items()]
    as_list.sort(key=lambda x: -x["denomination_paise"])
    total_check = sum(x["denomination_paise"] * x["count"] for x in as_list)
    return {"amount_paise": amount_paise, "breakdown": as_list, "total_reconstructed_paise": total_check, "matches_input": total_check == amount_paise, "stats": stats.as_dict()}

def schedule_shifts():
    from backend.services.budget_service import DEMO_SHIFTS # Keep shifts hardcoded for now
    ids, stats = greedy.interval_scheduling(DEMO_SHIFTS)
    chosen = [s for s in DEMO_SHIFTS if s["id"] in ids]
    total_hours = sum(s["end"] - s["start"] for s in chosen)
    return {"selected": chosen, "total_hours": total_hours, "all_shifts": DEMO_SHIFTS, "stats": stats.as_dict()}

def compress_expense_log(conn):
    rows = conn.execute("SELECT description FROM expenses").fetchall()
    text = "\n".join(r["description"] for r in rows if r["description"])
    if not text: return {"error": "no expense descriptions to compress"}
    codes, root, build_stats = huffman.build_huffman(text)
    bits, enc_stats = huffman.huffman_encode(text, codes)
    original_bits = len(text) * 8
    compressed_bits = len(bits)
    freq = {}
    for ch in text: freq[ch] = freq.get(ch, 0) + 1
    top = [{"char": ch if ch != "\n" else "\\n", "code": code, "freq": freq[ch], "bits": len(code)} for ch, code in codes.items()]
    top.sort(key=lambda x: -(x["freq"] * x["bits"]))
    return {"original_chars": len(text), "original_bits": original_bits, "compressed_bits": compressed_bits, "compression_ratio": round(compressed_bits / original_bits, 4), "unique_chars": len(codes), "prefix_free": huffman.is_prefix_free(codes), "top_codes": top[:10], "build_stats": build_stats.as_dict(), "encode_stats": enc_stats.as_dict()}

# Keep shifts hardcoded since they are a demo concept
DEMO_SHIFTS = [
    {"id": 1, "name": "Library assistant", "start": 9, "end": 11},
    {"id": 2, "name": "Cafe counter", "start": 10, "end": 13},
    {"id": 3, "name": "Teaching assistant", "start": 14, "end": 16},
    {"id": 4, "name": "Lab monitor", "start": 15, "end": 17},
    {"id": 5, "name": "Evening tutor", "start": 18, "end": 20},
    {"id": 6, "name": "Weekend library", "start": 11, "end": 14},
    {"id": 7, "name": "Cafe evening", "start": 17, "end": 21},
    {"id": 8, "name": "Lab night shift", "start": 19, "end": 22},
]
