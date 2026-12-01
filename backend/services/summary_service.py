"""Natural-language summary service (Phase B.4).

Composes a 4-6 sentence prose summary by delegating to existing analytics
services ? no new algorithms. The DAA footprint is what those services call:
  - divide_conquer.max_sum_subarray_dc   -> best savings streak
  - order_stats.median / .percentile      -> savings rate P10/median/P90
  - divide_conquer.closest_pair           -> duplicate detection

Returns:
    {
        "text":            str,                       # full paragraph
        "sections":        [{kind, text, data}],      # structured for templating
        "period":          "month" | "quarter" | "year",
        "generated_at":    ISO timestamp,
        "algorithm_stats": {source: {comparisons: ...}},
    }
"""

from datetime import date, datetime, timedelta


_PERIOD_DAYS   = {"month": 30, "quarter": 90, "year": 365}
_PERIOD_MONTHS = {"month": 1,  "quarter": 3,  "year": 12}
_PERIOD_LABEL  = {"month": "30 days", "quarter": "90 days", "year": "365 days"}


def _money(paise: int) -> str:
    """Render integer paise as ? with comma grouping; show paise decimals only when nonzero."""
    sign = "-" if paise < 0 else ""
    abs_p = abs(paise)
    rupees = abs_p // 100
    remainder = abs_p % 100
    if remainder == 0:
        return f"{sign}\u20b9{rupees:,}"
    return f"{sign}\u20b9{rupees:,}.{remainder:02d}"


class SummaryService:
    def __init__(self, conn, analytics_svc, net_svc):
        self.conn = conn
        self.analytics = analytics_svc
        self.net = net_svc

    # ---------- internals ----------

    def _period_spend(self, user_id, today, days):
        """Sum expenses in [today-days, today] and (today-2*days, today-days)."""
        this_start = (today - timedelta(days=days)).isoformat()
        prev_start = (today - timedelta(days=2 * days)).isoformat()

        sql = "SELECT amount_paise, date FROM expenses WHERE date >= ?"
        params = [prev_start]
        if user_id is not None:
            sql += " AND user_id = ?"
            params.append(user_id)

        this_sum = 0
        prev_sum = 0
        for r in self.conn.execute(sql, params).fetchall():
            if r["date"] >= this_start:
                this_sum += r["amount_paise"]
            else:
                prev_sum += r["amount_paise"]
        return this_sum, prev_sum

    # ---------- public API ----------

    def natural(self, user_id=None, period="month"):
        today  = date.today()
        days   = _PERIOD_DAYS[period]
        months = _PERIOD_MONTHS[period]
        label  = _PERIOD_LABEL[period]

        sections = []
        algorithm_stats = {}

        # ----- 1. Spend -----
        this_spend, prev_spend = self._period_spend(user_id, today, days)
        sections.append({
            "kind": "spend",
            "text": f"You spent {_money(this_spend)} in the last {label}.",
            "data": {"spent_paise": this_spend,
                     "prev_spent_paise": prev_spend,
                     "days": days},
        })

        # ----- 2. Trend -----
        if prev_spend > 0:
            pct = round((this_spend - prev_spend) / prev_spend * 100, 1)
            if pct == 0:
                trend_text = f"That's exactly on par with the previous {label}."
            else:
                direction = "more" if pct > 0 else "less"
                trend_text = (
                    f"That's {abs(pct)}% {direction} than the previous {label}."
                )
        elif this_spend > 0:
            trend_text = f"No spending in the previous {label} to compare."
        else:
            trend_text = "No expenses recorded this period."
        sections.append({
            "kind": "trend",
            "text": trend_text,
            "data": {"this_paise": this_spend, "prev_paise": prev_spend},
        })

        # ----- 3. Top category -----
        totals = self.analytics.category_totals(user_id=user_id)
        if totals:
            top = totals[0]
            sections.append({
                "kind": "category",
                "text": (f"Your top category is {top['category']} at "
                         f"{_money(top['total_paise'])} across "
                         f"{top['count']} transactions."),
                "data": top,
            })
        else:
            sections.append({
                "kind": "category",
                "text": "No category spending yet.",
                "data": {},
            })

        # ----- 4. Best savings streak -----
        net_data = self.net.net_income(user_id=user_id, months=months)
        algorithm_stats["net_income"] = net_data.get("stats", {})
        streak = net_data.get("best_streak")
        if streak:
            sections.append({
                "kind": "streak",
                "text": (f"Your best savings streak ran from "
                         f"{streak['from_month']} to {streak['to_month']}, "
                         f"totalling {_money(streak['sum_paise'])}."),
                "data": streak,
            })
        else:
            sections.append({
                "kind": "streak",
                "text": f"No positive savings streak in the last {months} month(s).",
                "data": {},
            })

        # ----- 5. Median savings rate -----
        rate = self.net.savings_rate(user_id=user_id, months=months)
        algorithm_stats["savings_rate"] = rate.get("stats", {})
        if rate.get("median_pct") is not None:
            sections.append({
                "kind": "savings",
                "text": (f"Your median savings rate is {rate['median_pct']}% "
                         f"(P10 {rate['p10_pct']}%, P90 {rate['p90_pct']}%)."),
                "data": rate,
            })
        else:
            sections.append({
                "kind": "savings",
                "text": "Not enough income data to compute a savings rate.",
                "data": rate,
            })

        # ----- 6. Duplicates -----
        dup = self.analytics.duplicates(user_id=user_id)
        algorithm_stats["duplicates"] = dup.get("stats", {})
        pair_count = len(dup.get("duplicates", [])) // 2   # returns [row_i, row_j] for one pair
        if pair_count:
            sections.append({
                "kind": "duplicates",
                "text": f"We flagged {pair_count} potential duplicate expense pair(s).",
                "data": dup,
            })
        else:
            sections.append({
                "kind": "duplicates",
                "text": "No duplicate expenses detected.",
                "data": {},
            })

        # ----- Compose -----
        text = " ".join(s["text"] for s in sections)
        return {
            "text": text,
            "sections": sections,
            "period": period,
            "generated_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "algorithm_stats": algorithm_stats,
        }
