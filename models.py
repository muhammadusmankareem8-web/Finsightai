"""
FinSight AI - Models / Data Access Layer
Thin query functions wrapping SQLite access. Kept framework-agnostic
(no Flask imports) so it's easy to unit test or port to an ORM later.
"""

from datetime import datetime, date, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, seed_default_categories


# ---------------------------------------------------------------------------
# USERS
# ---------------------------------------------------------------------------

def create_user(full_name, email, password):
    with get_db() as db:
        existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return None, "An account with this email already exists."
        pw_hash = generate_password_hash(password)
        cur = db.execute(
            "INSERT INTO users (full_name, email, password_hash) VALUES (?,?,?)",
            (full_name, email, pw_hash),
        )
        user_id = cur.lastrowid
        seed_default_categories(user_id, db)
        log_activity(db, user_id, "account_created", f"Account created for {email}")
        return user_id, None


def verify_login(email, password):
    with get_db() as db:
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            return None, "Invalid email or password."
        if not check_password_hash(user["password_hash"], password):
            return None, "Invalid email or password."
        db.execute("UPDATE users SET last_login = ? WHERE id = ?", (datetime.now(), user["id"]))
        log_activity(db, user["id"], "login", "User logged in")
        return dict(user), None


def get_user(user_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


def update_user_settings(user_id, **fields):
    if not fields:
        return
    allowed = {"full_name", "currency", "language", "theme", "monthly_income_target"}
    sets = [f"{k} = ?" for k in fields if k in allowed]
    values = [v for k, v in fields.items() if k in allowed]
    if not sets:
        return
    values.append(user_id)
    with get_db() as db:
        db.execute(f"UPDATE users SET {', '.join(sets)} WHERE id = ?", values)


def change_password(user_id, new_password):
    with get_db() as db:
        db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(new_password), user_id),
        )


def set_reset_token(email, token, expires):
    with get_db() as db:
        user = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            return False
        db.execute(
            "UPDATE users SET reset_token = ?, reset_token_expires = ? WHERE id = ?",
            (token, expires, user["id"]),
        )
        return True


def get_user_by_reset_token(token):
    with get_db() as db:
        row = db.execute(
            "SELECT * FROM users WHERE reset_token = ? AND reset_token_expires > ?",
            (token, datetime.now()),
        ).fetchone()
        return dict(row) if row else None


# ---------------------------------------------------------------------------
# ACTIVITY LOG
# ---------------------------------------------------------------------------

def log_activity(db, user_id, action, details="", ip_address=None):
    db.execute(
        "INSERT INTO activity_logs (user_id, action, details, ip_address) VALUES (?,?,?,?)",
        (user_id, action, details, ip_address),
    )


# ---------------------------------------------------------------------------
# CATEGORIES
# ---------------------------------------------------------------------------

def get_categories(user_id, type_=None):
    with get_db() as db:
        if type_:
            rows = db.execute(
                "SELECT * FROM categories WHERE user_id = ? AND type = ? ORDER BY name",
                (user_id, type_),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM categories WHERE user_id = ? ORDER BY type, name", (user_id,)
            ).fetchall()
        return [dict(r) for r in rows]


def create_category(user_id, name, type_, icon="fa-circle", color="#94A3B8"):
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO categories (user_id, name, type, icon, color, is_custom) VALUES (?,?,?,?,?,1)",
            (user_id, name, type_, icon, color),
        )
        return cur.lastrowid


def delete_category(user_id, category_id):
    with get_db() as db:
        db.execute("DELETE FROM categories WHERE id = ? AND user_id = ? AND is_custom = 1", (category_id, user_id))


# ---------------------------------------------------------------------------
# TRANSACTIONS
# ---------------------------------------------------------------------------

def create_transaction(user_id, type_, amount, category_id, description, merchant,
                        payment_method, txn_date, waste_class="essential", is_recurring=0):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO transactions
               (user_id, category_id, type, amount, description, merchant, payment_method,
                waste_class, is_recurring, txn_date)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (user_id, category_id, type_, amount, description, merchant, payment_method,
             waste_class, is_recurring, txn_date),
        )
        log_activity(db, user_id, "transaction_added", f"{type_} of {amount} added")
        return cur.lastrowid


def update_transaction(user_id, txn_id, **fields):
    allowed = {"category_id", "amount", "description", "merchant", "payment_method",
               "txn_date", "waste_class", "is_recurring", "type"}
    sets = [f"{k} = ?" for k in fields if k in allowed]
    values = [v for k, v in fields.items() if k in allowed]
    if not sets:
        return
    values += [txn_id, user_id]
    with get_db() as db:
        db.execute(f"UPDATE transactions SET {', '.join(sets)} WHERE id = ? AND user_id = ?", values)


def delete_transaction(user_id, txn_id):
    with get_db() as db:
        db.execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (txn_id, user_id))


def get_transactions(user_id, start_date=None, end_date=None, type_=None, category_id=None,
                      search=None, limit=None, offset=0):
    query = """SELECT t.*, c.name as category_name, c.icon as category_icon, c.color as category_color
               FROM transactions t LEFT JOIN categories c ON t.category_id = c.id
               WHERE t.user_id = ?"""
    params = [user_id]
    if start_date:
        query += " AND t.txn_date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND t.txn_date <= ?"
        params.append(end_date)
    if type_:
        query += " AND t.type = ?"
        params.append(type_)
    if category_id:
        query += " AND t.category_id = ?"
        params.append(category_id)
    if search:
        query += """ AND (t.description LIKE ? OR t.merchant LIKE ? OR t.payment_method LIKE ?
                     OR CAST(t.amount AS TEXT) LIKE ?)"""
        like = f"%{search}%"
        params += [like, like, like, like]
    query += " ORDER BY t.txn_date DESC, t.id DESC"
    if limit:
        query += " LIMIT ? OFFSET ?"
        params += [limit, offset]
    with get_db() as db:
        rows = db.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_transaction(user_id, txn_id):
    with get_db() as db:
        row = db.execute("SELECT * FROM transactions WHERE id = ? AND user_id = ?", (txn_id, user_id)).fetchone()
        return dict(row) if row else None


def sum_transactions(user_id, type_, start_date=None, end_date=None):
    query = "SELECT COALESCE(SUM(amount),0) as total FROM transactions WHERE user_id = ? AND type = ?"
    params = [user_id, type_]
    if start_date:
        query += " AND txn_date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND txn_date <= ?"
        params.append(end_date)
    with get_db() as db:
        return db.execute(query, params).fetchone()["total"]


# ---------------------------------------------------------------------------
# BUDGETS
# ---------------------------------------------------------------------------

def create_budget(user_id, name, category_id, amount_limit, period, start_date):
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO budgets (user_id, category_id, name, amount_limit, period, start_date) VALUES (?,?,?,?,?,?)",
            (user_id, category_id, name, amount_limit, period, start_date),
        )
        return cur.lastrowid


def get_budgets(user_id):
    with get_db() as db:
        rows = db.execute(
            """SELECT b.*, c.name as category_name, c.icon as category_icon, c.color as category_color
               FROM budgets b LEFT JOIN categories c ON b.category_id = c.id
               WHERE b.user_id = ? ORDER BY b.created_at DESC""",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_budget(user_id, budget_id):
    with get_db() as db:
        db.execute("DELETE FROM budgets WHERE id = ? AND user_id = ?", (budget_id, user_id))


def period_bounds(period, start_date_str):
    """Return (start, end) date strings for the CURRENT cycle of a budget period."""
    today = date.today()
    if period == "weekly":
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
    elif period == "yearly":
        start = date(today.year, 1, 1)
        end = date(today.year, 12, 31)
    else:  # monthly
        start = date(today.year, today.month, 1)
        next_month = start.replace(day=28) + timedelta(days=4)
        end = next_month - timedelta(days=next_month.day)
    return start.isoformat(), end.isoformat()


# ---------------------------------------------------------------------------
# SAVINGS GOALS
# ---------------------------------------------------------------------------

def create_savings_goal(user_id, name, icon, target_amount, target_date, current_amount=0):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO savings_goals (user_id, name, icon, target_amount, current_amount, target_date)
               VALUES (?,?,?,?,?,?)""",
            (user_id, name, icon, target_amount, current_amount, target_date),
        )
        return cur.lastrowid


def get_savings_goals(user_id):
    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM savings_goals WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def contribute_to_goal(user_id, goal_id, amount, note=""):
    with get_db() as db:
        goal = db.execute(
            "SELECT * FROM savings_goals WHERE id = ? AND user_id = ?", (goal_id, user_id)
        ).fetchone()
        if not goal:
            return False
        db.execute(
            "UPDATE savings_goals SET current_amount = current_amount + ? WHERE id = ?",
            (amount, goal_id),
        )
        db.execute(
            "INSERT INTO savings_contributions (goal_id, amount, note) VALUES (?,?,?)",
            (goal_id, amount, note),
        )
        return True


def delete_savings_goal(user_id, goal_id):
    with get_db() as db:
        db.execute("DELETE FROM savings_goals WHERE id = ? AND user_id = ?", (goal_id, user_id))


# ---------------------------------------------------------------------------
# BILLS
# ---------------------------------------------------------------------------

def create_bill(user_id, name, bill_type, amount, due_day, autopay=0):
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO bills (user_id, name, bill_type, amount, due_day, autopay) VALUES (?,?,?,?,?,?)",
            (user_id, name, bill_type, amount, due_day, autopay),
        )
        return cur.lastrowid


def get_bills(user_id):
    with get_db() as db:
        rows = db.execute("SELECT * FROM bills WHERE user_id = ? ORDER BY due_day", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def mark_bill_paid(user_id, bill_id, paid=1):
    with get_db() as db:
        db.execute(
            "UPDATE bills SET is_paid_this_cycle = ? WHERE id = ? AND user_id = ?",
            (paid, bill_id, user_id),
        )


def delete_bill(user_id, bill_id):
    with get_db() as db:
        db.execute("DELETE FROM bills WHERE id = ? AND user_id = ?", (bill_id, user_id))


# ---------------------------------------------------------------------------
# INVESTMENTS
# ---------------------------------------------------------------------------

def create_investment(user_id, name, investment_type, amount_invested, current_value, purchase_date):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO investments (user_id, name, investment_type, amount_invested, current_value, purchase_date)
               VALUES (?,?,?,?,?,?)""",
            (user_id, name, investment_type, amount_invested, current_value, purchase_date),
        )
        return cur.lastrowid


def get_investments(user_id):
    with get_db() as db:
        rows = db.execute("SELECT * FROM investments WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def delete_investment(user_id, inv_id):
    with get_db() as db:
        db.execute("DELETE FROM investments WHERE id = ? AND user_id = ?", (inv_id, user_id))


# ---------------------------------------------------------------------------
# LOANS
# ---------------------------------------------------------------------------

def create_loan(user_id, name, principal, interest_rate, monthly_emi, start_date):
    with get_db() as db:
        cur = db.execute(
            """INSERT INTO loans (user_id, name, principal, interest_rate, monthly_emi, remaining_balance, start_date)
               VALUES (?,?,?,?,?,?,?)""",
            (user_id, name, principal, interest_rate, monthly_emi, principal, start_date),
        )
        return cur.lastrowid


def get_loans(user_id):
    with get_db() as db:
        rows = db.execute("SELECT * FROM loans WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def record_loan_payment(user_id, loan_id, amount):
    with get_db() as db:
        db.execute(
            "UPDATE loans SET remaining_balance = MAX(0, remaining_balance - ?) WHERE id = ? AND user_id = ?",
            (amount, loan_id, user_id),
        )


def delete_loan(user_id, loan_id):
    with get_db() as db:
        db.execute("DELETE FROM loans WHERE id = ? AND user_id = ?", (loan_id, user_id))


# ---------------------------------------------------------------------------
# NOTIFICATIONS
# ---------------------------------------------------------------------------

def create_notification(user_id, title, message, severity="info"):
    with get_db() as db:
        db.execute(
            "INSERT INTO notifications (user_id, title, message, severity) VALUES (?,?,?,?)",
            (user_id, title, message, severity),
        )


def get_notifications(user_id, unread_only=False):
    query = "SELECT * FROM notifications WHERE user_id = ?"
    params = [user_id]
    if unread_only:
        query += " AND is_read = 0"
    query += " ORDER BY created_at DESC LIMIT 50"
    with get_db() as db:
        rows = db.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def mark_notification_read(user_id, notif_id):
    with get_db() as db:
        db.execute("UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?", (notif_id, user_id))
