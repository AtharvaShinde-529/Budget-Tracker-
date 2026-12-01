"""Earning service (Phase B). Mirrors ExpenseService for the income side.

Business rules identical to ExpenseService:
  - Money is integer paise, never float.
  - Every mutation pushes a (do, undo) pair onto this service's undo stack.
  - Sorting goes through backend.algorithms.sorting (never sorted()).
  - Range search uses lower_bound / upper_bound after sorting by date.
  - Undo/redo stacks are separate from the expense service so the two
    sides never interfere.
"""

from datetime import datetime

from backend.algorithms import searching, sorting
from backend.algorithms.structures import Stack


GLOBAL_EARNING_UNDO_STACK = Stack()
GLOBAL_EARNING_REDO_STACK = Stack()


SORT_FUNCS = {
    "insertion_sort": sorting.insertion_sort,
    "selection_sort": sorting.selection_sort,
    "bubble_sort":    sorting.bubble_sort,
    "merge_sort":     sorting.merge_sort,
    "quick_sort":     sorting.quick_sort,
    "heap_sort":      sorting.heap_sort,
    "counting_sort":  sorting.counting_sort,
    "radix_sort":     sorting.radix_sort,
}
NON_COMPARISON_SORTS = {"counting_sort", "radix_sort"}


class _Rev:
    """Reverse-comparison wrapper so descending sorts stay stable."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def __lt__(self, o):  return self.v > o.v
    def __gt__(self, o):  return self.v < o.v
    def __le__(self, o):  return self.v >= o.v
    def __ge__(self, o):  return self.v <= o.v
    def __eq__(self, o):  return self.v == o.v
    def __hash__(self):   return hash(("_Rev", self.v))


def _stats_dict(algorithm, stats):
    return {
        "algorithm": algorithm,
        "comparisons": stats.comparisons,
        "swaps": stats.swaps,
        "calls": stats.calls,
        "max_depth": stats.max_depth,
    }


class EarningService:
    FIELDS = ("amount_paise", "date", "source", "description")

    def __init__(self, conn):
        self.conn = conn
        self.undo_stack = GLOBAL_EARNING_UNDO_STACK
        self.redo_stack = GLOBAL_EARNING_REDO_STACK

    # ---------- helpers ----------

    def _default_user_id(self) -> int:
        row = self.conn.execute(
            "SELECT id FROM users WHERE role='user' ORDER BY id LIMIT 1"
        ).fetchone()
        if row:
            return row["id"]
        row = self.conn.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()
        return row["id"] if row else 1

    # ---------- reads ----------

    def _fetch_all(self, user_id=None):
        sql = """
        SELECT id, amount_paise, date, source, description, created_at
        FROM earnings
        """
        params = []
        if user_id is not None:
            sql += " WHERE user_id = ?"
            params.append(user_id)
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def list_sorted(self, field="date", order="asc", algorithm="merge_sort", user_id=None):
        rows = self._fetch_all(user_id=user_id)
        fn = SORT_FUNCS.get(algorithm)
        if fn is None:
            raise ValueError(f"unknown algorithm: {algorithm}")
        descending = order == "desc"

        if algorithm in NON_COMPARISON_SORTS:
            if field != "amount_paise":
                raise ValueError(
                    f"{algorithm} sorts integer keys only; use field='amount_paise' "
                    f"(got field='{field}')"
                )
            amounts = [r["amount_paise"] for r in rows]
            sorted_amounts, stats = fn(amounts)
            if descending:
                sorted_amounts = sorted_amounts[::-1]
            by_amount = {}
            for r in rows:
                by_amount.setdefault(r["amount_paise"], []).append(r)
            out_rows = [by_amount[amt].pop(0) for amt in sorted_amounts]
            return out_rows, _stats_dict(algorithm, stats), field, order

        key_fn = {
            "date":         lambda r: r["date"],
            "amount_paise": lambda r: r["amount_paise"],
            "source":       lambda r: r["source"],
            "description":  lambda r: r["description"].lower(),
        }[field]

        keyed = [
            ((_Rev(key_fn(r)) if descending else key_fn(r)), i, r)
            for i, r in enumerate(rows)
        ]
        sorted_keyed, stats = fn(keyed)
        return [t[2] for t in sorted_keyed], _stats_dict(algorithm, stats), field, order

    def search_range(self, from_date=None, to_date=None, keyword="", user_id=None):
        rows = self._fetch_all(user_id=user_id)
        rows_by_date, _ = sorting.merge_sort(
            [(r["date"], i, r) for i, r in enumerate(rows)]
        )
        sorted_dates = [t[0] for t in rows_by_date]
        sorted_rows = [t[2] for t in rows_by_date]

        total_cmp = 0
        lo = 0
        hi = len(sorted_dates)
        if from_date:
            lo, s = searching.lower_bound(sorted_dates, from_date)
            total_cmp += s.comparisons
        if to_date:
            hi, s = searching.lower_bound(sorted_dates, to_date + "\uffff")
            total_cmp += s.comparisons

        window = sorted_rows[lo:hi]
        if keyword:
            kw = keyword.lower()
            window = [
                r for r in window
                if kw in r["description"].lower() or kw in r["source"].lower()
            ]
        return window, total_cmp

    # ---------- internal helpers ----------

    def _row_fields(self, earning_id):
        row = self.conn.execute(
            "SELECT amount_paise, date, source, description, user_id "
            "FROM earnings WHERE id = ?",
            (earning_id,),
        ).fetchone()
        return dict(row) if row else None

    def _apply_op(self, op):
        kind = op["op"]
        if kind == "delete":
            self.conn.execute("DELETE FROM earnings WHERE id = ?", (op["earning_id"],))
        elif kind == "restore":
            sets = ", ".join(f"{k} = ?" for k in op["fields"])
            self.conn.execute(
                f"UPDATE earnings SET {sets} WHERE id = ?",
                list(op["fields"].values()) + [op["earning_id"]],
            )
        elif kind == "insert_with_id":
            f = op["fields"]
            user_id = f.get("user_id") or self._default_user_id()
            self.conn.execute(
                "INSERT INTO earnings "
                "(id, amount_paise, date, source, description, created_at, user_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    op["id"], f["amount_paise"], f["date"], f["source"],
                    f["description"],
                    datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), user_id,
                ),
            )
        else:
            raise ValueError(f"unknown op {kind}")

    def _push_action(self, do, undo):
        self.undo_stack.push({"do": do, "undo": undo})
        while self.redo_stack:
            self.redo_stack.pop()

    # ---------- mutations ----------

    def create(self, payload):
        now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        user_id = payload.get("user_id") or self._default_user_id()
        cur = self.conn.execute(
            "INSERT INTO earnings "
            "(amount_paise, date, source, description, created_at, user_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                payload["amount_paise"], payload["date"],
                payload.get("source", "other"),
                payload.get("description", ""),
                now, user_id,
            ),
        )
        new_id = cur.lastrowid
        fields = self._row_fields(new_id)
        self._push_action(
            do={"op": "insert_with_id", "id": new_id, "fields": fields},
            undo={"op": "delete", "earning_id": new_id},
        )
        return new_id

    def update(self, earning_id, payload):
        old_fields = self._row_fields(earning_id)
        if old_fields is None:
            raise ValueError(f"earning {earning_id} not found")
        sets, values = [], []
        for k in self.FIELDS:
            if payload.get(k) is not None:
                sets.append(f"{k} = ?")
                values.append(payload[k])
        if not sets:
            return
        values.append(earning_id)
        self.conn.execute(f"UPDATE earnings SET {', '.join(sets)} WHERE id = ?", values)
        new_fields = self._row_fields(earning_id)
        self._push_action(
            do={"op": "restore", "earning_id": earning_id, "fields": new_fields},
            undo={"op": "restore", "earning_id": earning_id, "fields": old_fields},
        )

    def delete(self, earning_id):
        old_fields = self._row_fields(earning_id)
        if old_fields is None:
            raise ValueError(f"earning {earning_id} not found")
        self.conn.execute("DELETE FROM earnings WHERE id = ?", (earning_id,))
        self._push_action(
            do={"op": "delete", "earning_id": earning_id},
            undo={"op": "insert_with_id", "id": earning_id, "fields": old_fields},
        )

    # ---------- undo / redo ----------

    def undo(self):
        if not self.undo_stack:
            raise ValueError("nothing to undo")
        entry = self.undo_stack.pop()
        self._apply_op(entry["undo"])
        self.redo_stack.push(entry)

    def redo(self):
        if not self.redo_stack:
            raise ValueError("nothing to redo")
        entry = self.redo_stack.pop()
        self._apply_op(entry["do"])
        self.undo_stack.push(entry)

    def undo_redo_status(self):
        return {
            "undo_depth": len(self.undo_stack),
            "redo_depth": len(self.redo_stack),
            "undo_available": bool(self.undo_stack),
            "redo_available": bool(self.redo_stack),
        }
