"""
FinSight AI - AI Financial Analysis Engine
Rule-based + statistical analysis engine (no external ML dependency
required, so it runs anywhere Python runs). Produces the behavioural
insights, waste classification, and plain-English report described in
the product brief.

Prediction method: weighted moving average over the last 3 months of
spending, with a linear trend adjustment - a transparent, explainable
approach appropriate for a personal-finance product (vs. a opaque
black-box model).
"""

from datetime import date, timedelta
from collections import defaultdict
import statistics
from config import Config
import models


def _month_bounds(year, month):
    start = date(year, month, 1)
    if month == 12:
        end = date(year, 12, 31)
    else:
        end = date(year, month + 1, 1) - timedelta(days=1)
    return start.isoformat(), end.isoformat()


def _last_n_months(n=6):
    """Return list of (year, month) tuples for the last n months, oldest first."""
    today = date.today()
    months = []
    y, m = today.year, today.month
    for _ in range(n):
        months.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return list(reversed(months))


def classify_waste(description, merchant, category_name):
    """
    Classify a transaction into essential / optional / luxury / waste
    using category defaults + keyword matching. Users can override
    manually; this is the automatic first pass.
    """
    text = f"{description or ''} {merchant or ''}".lower()

    for kw in Config.WASTE_KEYWORDS:
        if kw in text:
            return "waste"

    essential_categories = {"Medical", "Utilities", "Internet", "Insurance", "Education",
                             "Investment", "Business", "Charity"}
    luxury_keywords = ["luxury", "designer", "premium brand", "first class", "5-star", "five star"]

    if any(kw in text for kw in luxury_keywords):
        return "luxury"
    if category_name in essential_categories:
        return "essential"
    if category_name in Config.WASTE_PRONE_CATEGORIES:
        return "optional"
    return "essential"


def analyze_user_finances(user_id):
    """
    Master analysis function. Returns a dict consumed by the dashboard,
    the AI Insights page, and the plain-English report generator.
    """
    today = date.today()
    cur_start, cur_end = _month_bounds(today.year, today.month)
    txns_all = models.get_transactions(user_id)
    txns_expense_all = [t for t in txns_all if t["type"] == "expense"]
    txns_income_all = [t for t in txns_all if t["type"] == "income"]

    if not txns_all:
        return _empty_analysis()

    # ---- Category spend + growth ----
    by_category = defaultdict(float)
    by_category_prev = defaultdict(float)
    prev_month = today.month - 1 or 12
    prev_year = today.year if today.month > 1 else today.year - 1
    prev_start, prev_end = _month_bounds(prev_year, prev_month)

    for t in txns_expense_all:
        if cur_start <= t["txn_date"] <= cur_end:
            by_category[t["category_name"] or "Other"] += t["amount"]
        if prev_start <= t["txn_date"] <= prev_end:
            by_category_prev[t["category_name"] or "Other"] += t["amount"]

    top_category = max(by_category.items(), key=lambda x: x[1])[0] if by_category else None

    fastest_growing, fastest_growth_pct = None, 0
    for cat, amt in by_category.items():
        prev_amt = by_category_prev.get(cat, 0)
        if prev_amt > 0:
            growth = ((amt - prev_amt) / prev_amt) * 100
        elif amt > 0:
            growth = 100
        else:
            growth = 0
        if growth > fastest_growth_pct:
            fastest_growth_pct = growth
            fastest_growing = cat

    # ---- Averages ----
    daily_totals = defaultdict(float)
    weekly_totals = defaultdict(float)
    monthly_totals = defaultdict(float)
    for t in txns_expense_all:
        d = date.fromisoformat(t["txn_date"])
        daily_totals[d.isoformat()] += t["amount"]
        weekly_totals[f"{d.isocalendar()[0]}-W{d.isocalendar()[1]}"] += t["amount"]
        monthly_totals[f"{d.year}-{d.month:02d}"] += t["amount"]

    daily_avg = statistics.mean(daily_totals.values()) if daily_totals else 0
    weekly_avg = statistics.mean(weekly_totals.values()) if weekly_totals else 0
    monthly_avg = statistics.mean(monthly_totals.values()) if monthly_totals else 0

    most_expensive_day = max(daily_totals.items(), key=lambda x: x[1]) if daily_totals else (None, 0)
    most_expensive_week = max(weekly_totals.items(), key=lambda x: x[1]) if weekly_totals else (None, 0)
    most_expensive_month = max(monthly_totals.items(), key=lambda x: x[1]) if monthly_totals else (None, 0)

    # ---- Most common category (by transaction count) ----
    cat_counts = defaultdict(int)
    for t in txns_expense_all:
        cat_counts[t["category_name"] or "Other"] += 1
    most_common_category = max(cat_counts.items(), key=lambda x: x[1])[0] if cat_counts else None

    # ---- Largest transaction / biggest unnecessary expense ----
    largest_txn = max(txns_expense_all, key=lambda t: t["amount"]) if txns_expense_all else None
    waste_txns = [t for t in txns_expense_all if t["waste_class"] == "waste"]
    biggest_waste = max(waste_txns, key=lambda t: t["amount"]) if waste_txns else None

    # ---- Recurring detection (same merchant/description recurring monthly) ----
    recurring = _detect_recurring(txns_expense_all)

    # ---- Waste totals (current month) ----
    cur_month_txns = [t for t in txns_expense_all if cur_start <= t["txn_date"] <= cur_end]
    waste_amount = sum(t["amount"] for t in cur_month_txns if t["waste_class"] == "waste")
    luxury_amount = sum(t["amount"] for t in cur_month_txns if t["waste_class"] == "luxury")
    optional_amount = sum(t["amount"] for t in cur_month_txns if t["waste_class"] == "optional")
    essential_amount = sum(t["amount"] for t in cur_month_txns if t["waste_class"] == "essential")
    total_month_expense = sum(t["amount"] for t in cur_month_txns)
    waste_pct = (waste_amount / total_month_expense * 100) if total_month_expense else 0

    # ---- Predictions (weighted moving average + trend, last 3 months) ----
    predicted_expense, predicted_savings = _predict_next_month(monthly_totals, txns_income_all)

    # ---- Income this month / overspending detection ----
    income_this_month = sum(t["amount"] for t in txns_income_all if cur_start <= t["txn_date"] <= cur_end)
    savings_this_month = income_this_month - total_month_expense
    savings_pct = (savings_this_month / income_this_month * 100) if income_this_month else 0
    is_overspending = income_this_month > 0 and total_month_expense > income_this_month

    # ---- Risky habits ----
    risky_habits = []
    if waste_pct > 15:
        risky_habits.append(f"Waste spending is {waste_pct:.0f}% of this month's expenses - well above the healthy 10% threshold.")
    if is_overspending:
        risky_habits.append("You are spending more than you earn this month.")
    if fastest_growing and fastest_growth_pct > 40:
        risky_habits.append(f"{fastest_growing} spending has grown {fastest_growth_pct:.0f}% versus last month.")
    if savings_pct < 10 and income_this_month > 0:
        risky_habits.append(f"Savings rate is only {savings_pct:.0f}% of income, below the recommended 20% target.")

    # ---- Financial health score (0-100) ----
    health_score = _compute_health_score(savings_pct, waste_pct, is_overspending, len(risky_habits))

    # ---- Recommended savings ----
    recommended_savings = round(waste_amount * 0.7 + optional_amount * 0.25, 0)

    return {
        "top_category": top_category,
        "fastest_growing_category": fastest_growing,
        "fastest_growth_pct": round(fastest_growth_pct, 1),
        "daily_avg": round(daily_avg, 2),
        "weekly_avg": round(weekly_avg, 2),
        "monthly_avg": round(monthly_avg, 2),
        "most_expensive_day": most_expensive_day,
        "most_expensive_week": most_expensive_week,
        "most_expensive_month": most_expensive_month,
        "most_common_category": most_common_category,
        "largest_transaction": dict(largest_txn) if largest_txn else None,
        "biggest_waste": dict(biggest_waste) if biggest_waste else None,
        "recurring_transactions": recurring,
        "waste_amount": round(waste_amount, 2),
        "waste_pct": round(waste_pct, 1),
        "luxury_amount": round(luxury_amount, 2),
        "optional_amount": round(optional_amount, 2),
        "essential_amount": round(essential_amount, 2),
        "predicted_next_month_expense": round(predicted_expense, 2),
        "predicted_next_month_savings": round(predicted_savings, 2),
        "income_this_month": round(income_this_month, 2),
        "expense_this_month": round(total_month_expense, 2),
        "savings_this_month": round(savings_this_month, 2),
        "savings_pct": round(savings_pct, 1),
        "is_overspending": is_overspending,
        "risky_habits": risky_habits,
        "health_score": health_score,
        "recommended_savings": recommended_savings,
        "category_breakdown": dict(by_category),
        "monthly_totals": dict(monthly_totals),
    }


def _empty_analysis():
    return {
        "top_category": None, "fastest_growing_category": None, "fastest_growth_pct": 0,
        "daily_avg": 0, "weekly_avg": 0, "monthly_avg": 0,
        "most_expensive_day": (None, 0), "most_expensive_week": (None, 0), "most_expensive_month": (None, 0),
        "most_common_category": None, "largest_transaction": None, "biggest_waste": None,
        "recurring_transactions": [], "waste_amount": 0, "waste_pct": 0, "luxury_amount": 0,
        "optional_amount": 0, "essential_amount": 0, "predicted_next_month_expense": 0,
        "predicted_next_month_savings": 0, "income_this_month": 0, "expense_this_month": 0,
        "savings_this_month": 0, "savings_pct": 0, "is_overspending": False, "risky_habits": [],
        "health_score": 50, "recommended_savings": 0, "category_breakdown": {}, "monthly_totals": {},
    }


def _detect_recurring(expense_txns, min_occurrences=2):
    groups = defaultdict(list)
    for t in expense_txns:
        key = (t["merchant"] or t["description"] or "").strip().lower()
        if key:
            groups[key].append(t)
    recurring = []
    for key, txns in groups.items():
        if len(txns) >= min_occurrences:
            months = {t["txn_date"][:7] for t in txns}
            if len(months) >= min_occurrences:
                recurring.append({
                    "name": txns[0]["merchant"] or txns[0]["description"],
                    "avg_amount": round(statistics.mean(t["amount"] for t in txns), 2),
                    "occurrences": len(txns),
                })
    recurring.sort(key=lambda x: -x["occurrences"])
    return recurring[:8]


def _predict_next_month(monthly_totals, income_txns):
    months_sorted = sorted(monthly_totals.keys())
    recent = [monthly_totals[m] for m in months_sorted[-3:]]
    if not recent:
        return 0, 0
    if len(recent) == 1:
        predicted_expense = recent[0]
    else:
        # weighted moving average: most recent month weighted highest
        weights = list(range(1, len(recent) + 1))
        predicted_expense = sum(v * w for v, w in zip(recent, weights)) / sum(weights)
        # linear trend nudge
        trend = recent[-1] - recent[0]
        predicted_expense += trend * 0.2

    recent_income_months = defaultdict(float)
    for t in income_txns:
        recent_income_months[t["txn_date"][:7]] += t["amount"]
    income_vals = list(recent_income_months.values())[-3:]
    avg_income = statistics.mean(income_vals) if income_vals else 0
    predicted_savings = avg_income - predicted_expense
    return max(predicted_expense, 0), predicted_savings


def _compute_health_score(savings_pct, waste_pct, is_overspending, risky_count):
    score = 50
    score += min(max(savings_pct, -20), 30)  # savings rate contributes up to +30
    score -= min(waste_pct, 30)              # waste drags it down, capped
    if is_overspending:
        score -= 20
    score -= risky_count * 3
    return int(max(0, min(100, round(score))))


def generate_plain_english_report(user_id):
    """Generate the human-readable monthly report described in the brief."""
    a = analyze_user_finances(user_id)
    user = models.get_user(user_id)
    symbol = Config.CURRENCY_SYMBOL if user and user.get("currency", "PKR") == "PKR" else user.get("currency", "PKR")

    if a["expense_this_month"] == 0:
        return ("Not enough transaction history yet this month to generate a full report. "
                "Add a few income and expense entries and check back here.")

    lines = []
    if a["income_this_month"] > 0 and a["top_category"]:
        cat_amt = a["category_breakdown"].get(a["top_category"], 0)
        cat_pct = (cat_amt / a["income_this_month"] * 100) if a["income_this_month"] else 0
        lines.append(
            f"This month you spent {cat_pct:.0f}% of your income on {a['top_category']}."
        )

    if a["waste_amount"] > 0:
        potential = round(a["waste_amount"] * 0.25, 0)
        lines.append(
            f"If you cut discretionary/waste spending by 25%, you could save approximately "
            f"{symbol}{potential:,.0f} every month."
        )

    if a["fastest_growing_category"] and a["fastest_growth_pct"] > 10:
        lines.append(
            f"{a['fastest_growing_category']} is your fastest-rising expense, up "
            f"{a['fastest_growth_pct']:.0f}% versus last month - worth a closer look."
        )

    if a["savings_pct"] >= 20:
        lines.append(f"You saved {a['savings_pct']:.0f}% of your income this month - a healthy rate, keep it up.")
    elif a["income_this_month"] > 0:
        lines.append(f"You saved {a['savings_pct']:.0f}% of your income this month, below the recommended 20% target.")

    if a["is_overspending"]:
        lines.append("Your expenses exceeded your income this month - review non-essential spending soon.")

    lines.append(
        f"Based on recent trends, expect around {symbol}{a['predicted_next_month_expense']:,.0f} in expenses "
        f"next month, leaving roughly {symbol}{a['predicted_next_month_savings']:,.0f} in savings."
    )

    return " ".join(lines)
