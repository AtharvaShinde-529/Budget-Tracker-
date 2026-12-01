"""Net analytics (Phase B.3): combines earnings and expenses per month.

Reuses existing algorithms from backend.algorithms:
  - divide_conquer.max_sum_subarray_dc -> best/worst net-income streak
  - order_stats.percentile             -> P10 / P50 / P90 savings rate

Business rules (same philosophy as ExpenseService / EarningService):
  - Money is integer paise, never float.
  - user_id filter honoured everywhere; role='admin' means user_id=None.
  - Returned rows are sorted chronologically (YYYY-MM lexicographic = natural).
"""

from collections import defaultdict

from backend.algorithms import divide_conquer, order_stats


class NetAnalyticsService:
    def __init__(self, conn):
        self.conn = conn

    # ---------- internals ----------

    def _monthly_totals(self, user_id=None, months=None):
        """Return list of {month, income_paise, expense_paise, net_paise,
        savings_rate_pct} sorted ascending by month."""
        earn_sql = "SELECT amount_paise, date FROM earnings"
        exp_sql = "SELECT amount_paise, date FROM expenses"

        earn_params, exp_params = [], []
        if user_id is not None:
            earn_sql += " WHERE user_id = ?"
            earn_params.append(user_id)
            exp_sql += " WHERE user_id = ?"
            exp_params.append(user_id)

        income_by_month = defaultdict(int)
        expense_by_month = defaultdict(int)

        for r in self.conn.execute(earn_sql, earn_params).fetchall():
            income_by_month[r["date"][:7]] += r["amount_paise"]
        for r in self.conn.execute(exp_sql, exp_params).fetchall():
            expense_by_month[r["date"][:7]] += r["amount_paise"]

        all_months = sorted(set(income_by_month) | set(expense_by_month))
        if months:
            all_months = all_months[-months:]

        rows = []
        for m in all_months:
            inc = income_by_month.get(m, 0)
            exp = expense_by_month.get(m, 0)
            net = inc - exp
            rate_pct = round((net / inc) * 100.0, 2) if inc > 0 else None
            rows.append({
                "month": m,
                "income_paise": inc,
                "expense_paise": exp,
                "net_paise": net,
                "savings_rate_pct": rate_pct,
            })
        return rows

    @staticmethod
    def _streak(rows, lo, hi, total):
        """Convert a (lo, hi, sum) subarray result into a month-labelled dict.
        Returns None for an empty series."""
        if lo is None or hi is None or hi <= lo:
            return None
        return {
            "from_month": rows[lo]["month"],
            "to_month":   rows[hi - 1]["month"],
            "window_months": hi - lo,
            "sum_paise": total,
        }

    # ---------- public API ----------

    def net_income(self, user_id=None, months=12):
        rows = self._monthly_totals(user_id=user_id, months=months)
        if not rows:
            return {
                "months": [],
                "months_count": 0,
                "total_income_paise": 0,
                "total_expense_paise": 0,
                "total_net_paise": 0,
                "best_streak": None,
                "worst_streak": None,
                "stats": {"best_comparisons": 0, "worst_comparisons": 0},
            }

        net_series = [r["net_paise"] for r in rows]
        negated   = [-x for x in net_series]

        best_sum, best_lo, best_hi, best_stats = \
            divide_conquer.max_sum_subarray_dc(net_series)
        neg_sum, worst_lo, worst_hi, worst_stats = \
            divide_conquer.max_sum_subarray_dc(negated)

        return {
            "months": rows,
            "months_count": len(rows),
            "total_income_paise":  sum(r["income_paise"]  for r in rows),
            "total_expense_paise": sum(r["expense_paise"] for r in rows),
            "total_net_paise":     sum(r["net_paise"]     for r in rows),
            "best_streak":  self._streak(rows, best_lo,  best_hi,  best_sum),
            "worst_streak": self._streak(rows, worst_lo, worst_hi, -neg_sum),
            "stats": {
                "best_comparisons":  best_stats.comparisons,
                "worst_comparisons": worst_stats.comparisons,
            },
        }

    def savings_rate(self, user_id=None, months=12):
        rows = self._monthly_totals(user_id=user_id, months=months)
        rates = [
            r["savings_rate_pct"] for r in rows
            if r["savings_rate_pct"] is not None
        ]

        if not rates:
            return {
                "months_considered": len(rows),
                "months_with_income": 0,
                "median_pct": None,
                "p10_pct": None,
                "p90_pct": None,
                "rates_by_month": [],
                "stats": {"median_comparisons": 0,
                          "p10_comparisons": 0,
                          "p90_comparisons": 0},
            }

        median_pct, m_stats = order_stats.median(rates)
        p10_pct, p10_stats = order_stats.percentile(rates, 10)
        p90_pct, p90_stats = order_stats.percentile(rates, 90)

        return {
            "months_considered":   len(rows),
            "months_with_income":  len(rates),
            "median_pct":          round(median_pct, 2),
            "p10_pct":             round(p10_pct, 2),
            "p90_pct":             round(p90_pct, 2),
            "rates_by_month": [
                {"month": r["month"], "rate_pct": r["savings_rate_pct"]}
                for r in rows if r["savings_rate_pct"] is not None
            ],
            "stats": {
                "median_comparisons":  m_stats.comparisons,
                "p10_comparisons":     p10_stats.comparisons,
                "p90_comparisons":     p90_stats.comparisons,
            },
        }
