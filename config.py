"""
FinSight AI - Configuration
Centralised app configuration. Switch DATABASE_URL to a MySQL/Postgres
connection string in production; the schema (database.py) uses only
ANSI-standard SQL types so it ports cleanly.
"""

import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # --- Core ---
    SECRET_KEY = os.environ.get("FINSIGHT_SECRET_KEY", "dev-secret-key-change-in-production-9f8a7b6c")
    DEBUG = os.environ.get("FINSIGHT_DEBUG", "1") == "1"

    # --- Database ---
    # SQLite for development. To move to MySQL/Postgres, point this at a
    # SQLAlchemy-style URL and swap database.py's connector accordingly.
    DATABASE_PATH = os.path.join(BASE_DIR, "database", "finsight.db")

    # --- Sessions / Auth ---
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(days=1)
    REMEMBER_ME_LIFETIME = timedelta(days=30)
    PASSWORD_MIN_LENGTH = 8

    # --- App defaults ---
    DEFAULT_CURRENCY = "PKR"
    CURRENCY_SYMBOL = "₨"
    DEFAULT_CATEGORIES_EXPENSE = [
        ("Food", "fa-utensils", "#FB7185"),
        ("Transport", "fa-car", "#FBBF24"),
        ("Fuel", "fa-gas-pump", "#F97316"),
        ("Shopping", "fa-bag-shopping", "#F472B6"),
        ("Medical", "fa-briefcase-medical", "#EF4444"),
        ("Education", "fa-graduation-cap", "#818CF8"),
        ("Entertainment", "fa-film", "#C084FC"),
        ("Travel", "fa-plane", "#38BDF8"),
        ("Family", "fa-people-roof", "#34D399"),
        ("Internet", "fa-wifi", "#22D3EE"),
        ("Utilities", "fa-bolt", "#FACC15"),
        ("Insurance", "fa-shield-halved", "#A3A3A3"),
        ("Investment", "fa-chart-line", "#4ADE80"),
        ("Charity", "fa-hand-holding-heart", "#FB923C"),
        ("Business", "fa-briefcase", "#60A5FA"),
        ("Other", "fa-ellipsis", "#94A3B8"),
    ]
    DEFAULT_CATEGORIES_INCOME = [
        ("Salary", "fa-money-check-dollar", "#34D399"),
        ("Freelancing", "fa-laptop-code", "#4ADE80"),
        ("Business", "fa-briefcase", "#60A5FA"),
        ("Scholarship", "fa-graduation-cap", "#818CF8"),
        ("Rental Income", "fa-house", "#38BDF8"),
        ("Passive Income", "fa-seedling", "#22D3EE"),
        ("Investments", "fa-chart-line", "#A3E635"),
        ("Other", "fa-ellipsis", "#94A3B8"),
    ]
    # Waste-classification hints: category-level defaults, refined per-transaction
    # by keyword matching in ai_engine.py
    WASTE_PRONE_CATEGORIES = {"Entertainment", "Shopping", "Food"}
    WASTE_KEYWORDS = [
        "delivery", "takeout", "take-out", "coffee", "cigarette", "late fee",
        "late payment", "impulse", "gaming", "loot box", "subscription",
        "energy drink", "candy", "vape",
    ]
