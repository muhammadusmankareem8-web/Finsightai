# FinSight AI

**"Know Where Every Rupee Goes."**

A production-quality personal financial intelligence web application built with Flask. FinSight AI doesn't just log transactions — it analyzes spending behaviour, detects wasteful habits, predicts next month's expenses, and generates plain-English financial reports, all from a rule-based/statistical AI engine that runs with zero external ML dependencies.

---

## 1. Features

### Dashboard
Current balance, monthly income/expense/savings, net worth, savings %, budget progress, upcoming bills, recent transactions, an AI-generated Financial Health Score (0–100), and a 6-month income vs. expense cash-flow chart — all with animated counters.

### AI Financial Analysis Engine (`ai_engine.py`)
Rule-based + statistical engine (no external ML service required) that computes, per user, on every page load:
- Top spending category & fastest-growing category
- Daily / weekly / monthly average spend
- Most expensive day, week, and month
- Most common expense category (by frequency)
- Largest transaction & biggest "waste" transaction
- Recurring transaction detection (same merchant repeating across months)
- Next-month expense & savings prediction (weighted moving average + linear trend)
- Overspending and risky-habit detection
- A plain-English monthly report, e.g. *"This month you spent 21% of your income on Food. If you cut discretionary/waste spending by 25%, you could save approximately ₨2,738 every month."*

### Smart Waste Detector
Every expense is auto-classified as **Essential / Optional / Luxury / Waste** using category defaults plus keyword matching (delivery, impulse, gaming, subscriptions, etc.), with monthly waste totals and a savings recommendation.

### Budget Intelligence
Create budgets (overall or per-category, weekly/monthly/yearly). Progress bars change colour at the thresholds from the brief: **50% blue → 75% yellow → 90% orange → 100% red**, each with a contextual message.

### Savings Planner
Multiple goals (Emergency Fund, Car, Bike, Laptop, Vacation, House, Wedding, Education, etc.) with target/current amount, remaining amount, completion %, and target date.

### Bills Manager
Electricity, Gas, Water, Internet, Mobile, Rent, Insurance, Credit Card, Loan, and custom bills, with due-day reminders surfaced on the dashboard 10 days out and colour-coded urgency.

### Investments & Loan Calculator
Stocks, Crypto, Gold, Savings Accounts, Mutual Funds, Bonds — with automatic Profit/Loss, ROI, and portfolio value. Loan tracking with EMI, remaining balance, and estimated interest paid/remaining.

### Analytics
Category pie chart, payment-method bar chart, year-over-year monthly comparison, and a spending calendar heat-map — all built with Chart.js from live data.

### Search, Filters & Export
Search transactions by amount, date, category, description, payment method, or merchant. Quick filters (Today, Yesterday, This Week/Month/Year, custom range). Export to **CSV, Excel (.xlsx), PDF**, or a browser-printable statement.

### Security
- Passwords hashed with Werkzeug's `generate_password_hash` (PBKDF2)
- CSRF protection on every POST form (Flask-WTF), including AJAX calls (theme toggle sends its token via a `<meta>` tag)
- Parameterized SQL everywhere — no string-built queries, SQL-injection safe
- Session cookies: `HttpOnly`, `SameSite=Lax`
- Security headers: `X-Content-Type-Options`, `X-Frame-Options`, basic CSP
- Server-side input validation & sanitization on every form
- Activity log table records logins, registrations, and transaction changes
- Password reset never reveals whether an email is registered

### Theming
Dark (default), Light, and Auto (follows OS `prefers-color-scheme`, resolved before first paint to avoid a flash of the wrong theme), toggleable from the topbar or Settings.

---

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+, Flask, Flask-WTF (CSRF) |
| Database | SQLite (dev) — schema uses only portable SQL types, so it maps directly onto MySQL/PostgreSQL for production |
| Frontend | HTML5, CSS3 (custom glassmorphism design system), Bootstrap 5, Vanilla JS (ES6) |
| Charts | Chart.js |
| Alerts | SweetAlert2 |
| Icons | Font Awesome 6 |
| Exports | `openpyxl` (Excel), `reportlab` (PDF), built-in `csv` |
| Auth | Werkzeug password hashing, Flask sessions (Remember Me via `session.permanent`) |

---

## 3. Project Structure

```
FinSightAI/
├── app.py                 # App factory, blueprint registration, security headers
├── config.py               # Central config: secrets, DB path, default categories
├── database.py              # SQLite schema (DDL) + connection helper
├── models.py                # Data access layer (all SQL lives here)
├── ai_engine.py              # AI analysis + waste classification + report generator
├── utils.py                 # Auth decorator, validators, CSV/Excel/PDF export helpers
├── requirements.txt
├── routes/
│   ├── auth.py             # Register, login, logout, forgot/reset password
│   ├── dashboard.py
│   ├── transactions.py       # CRUD + search/filter + CSV/Excel/PDF/Print export
│   ├── budgets.py
│   ├── savings.py            # Savings goals
│   ├── bills.py
│   ├── investments.py
│   ├── loans.py
│   ├── analytics.py           # Charts + AI report page
│   ├── settings.py            # Profile, password, theme, DB backup
│   └── categories.py           # Custom category CRUD
├── templates/
│   ├── base.html             # Sidebar shell, topbar, flash messages, theme boot script
│   ├── dashboard.html, transactions.html, budgets.html, savings.html,
│   │   bills.html, investments.html, loans.html, analytics.html, settings.html
│   ├── print_report.html       # Standalone printable statement
│   ├── auth/                 # login, register, forgot_password, reset_password
│   └── errors/                # 404, 500
├── static/
│   ├── css/style.css          # Full design system (dark + light theme variables)
│   └── js/main.js             # Sidebar, theme toggle, animated counters, health ring
└── database/                # SQLite file lives here at runtime
```

---

## 4. Installation

**Requirements:** Python 3.10+

```bash
cd FinSightAI
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

python app.py
```

Visit **http://127.0.0.1:5000** — the database and default categories are created automatically on first run.

Register a new account, then start adding transactions. The AI Analytics page needs a little transaction history to generate a meaningful report; a fresh account shows neutral defaults.

### Environment variables (optional, recommended for production)
```bash
export FINSIGHT_SECRET_KEY="a-long-random-string"
export FINSIGHT_DEBUG="0"
```

---

## 5. Moving to MySQL / PostgreSQL

The schema in `database.py` intentionally uses only portable types (`INTEGER`, `TEXT`, `REAL`, `TIMESTAMP`, `DATE`) and standard `CREATE TABLE IF NOT EXISTS` statements — no SQLite-only syntax. To move to MySQL/PostgreSQL:

1. Swap the connector in `database.py` (`sqlite3.connect`) for `psycopg2`/`PyMySQL`, keeping the same `get_db()` context-manager interface so `models.py` doesn't need to change.
2. Point `Config.DATABASE_PATH` (or a new `DATABASE_URL`) at your connection string.
3. Run the same `SCHEMA` script once against the new database (translate `AUTOINCREMENT` → `AUTO_INCREMENT` / `SERIAL` depending on target).

---

## 6. Deployment Notes

- Run behind a production WSGI server (Gunicorn/uWSGI) and a reverse proxy (Nginx) — `ProxyFix` is already wired in `app.py`.
- Set `FINSIGHT_SECRET_KEY` and `FINSIGHT_DEBUG=0` in the environment.
- Wire a real email provider into `send_verification_email` / `send_reset_email` in `routes/auth.py` — both are single, clearly marked integration points that currently log the link instead of sending mail.
- Serve `static/` via Nginx or a CDN in production.
- Point `DATABASE_PATH` at a persistent volume, or migrate to Postgres/MySQL per §5 — SQLite alone is not recommended for concurrent multi-user production traffic.

---

## 7. Notes on the AI Engine

The prediction and classification logic is intentionally **transparent and rule-based** rather than a black-box ML model — appropriate for a personal-finance product where users need to trust and understand *why* a number appears. Predictions use a weighted moving average over the last three months with a linear trend adjustment; waste classification combines category defaults with keyword matching on transaction descriptions/merchants. Both are easy to audit and extend in `ai_engine.py`.

---

## 8. Tested Flows

The following have been exercised end-to-end (registration → login → CRUD → export) during development: account registration, login/logout, forgot/reset password, adding income and expense transactions (with automatic waste classification), budgets, savings goals with contributions, bills, investments, loans, and CSV/Excel/PDF/print exports. Unauthenticated access to every protected route correctly redirects to `/login`.
