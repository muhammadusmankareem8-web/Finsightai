"""
FinSight AI - Application Entry Point
"Know Where Every Rupee Goes."

Run with: python app.py
Then visit http://127.0.0.1:5000
"""

import logging
from flask import Flask, session, g, render_template
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_wtf import CSRFProtect

from config import Config
from database import init_db
import models

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    logging.basicConfig(level=logging.INFO)

    # --- CSRF protection on every state-changing request (all POST forms
    # must include the {{ csrf_token() }} hidden field - see base.html) ---
    csrf.init_app(app)

    @app.context_processor
    def inject_csrf():
        from flask_wtf.csrf import generate_csrf
        return {"csrf_token": generate_csrf}

    # --- Register blueprints ---
    from routes.auth import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.transactions import transactions_bp
    from routes.budgets import budgets_bp
    from routes.savings import savings_bp
    from routes.bills import bills_bp
    from routes.investments import investments_bp
    from routes.loans import loans_bp
    from routes.analytics import analytics_bp
    from routes.settings import settings_bp
    from routes.categories import categories_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(budgets_bp)
    app.register_blueprint(savings_bp)
    app.register_blueprint(bills_bp)
    app.register_blueprint(investments_bp)
    app.register_blueprint(loans_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(categories_bp)

    # --- Security headers (basic hardening; a reverse proxy/WAF should add more in prod) ---
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
            "font-src 'self' https://cdnjs.cloudflare.com;"
        )
        return response

    # --- Inject current user + theme into every template ---
    @app.context_processor
    def inject_globals():
        current_user = None
        if "user_id" in session:
            current_user = models.get_user(session["user_id"])
        return {
            "current_user": current_user,
            "theme": session.get("theme", "dark"),
            "app_name": "FinSight AI",
            "app_tagline": "Know Where Every Rupee Goes.",
        }

    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def csrf_error(e):
        from flask import flash, redirect, request as req, url_for as _url_for
        flash("Your session expired or the form was tampered with. Please try again.", "danger")
        return redirect(req.referrer or _url_for("dashboard.index"))

    # --- Error handlers ---
    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(e):
        app.logger.exception("Internal server error")
        return render_template("errors/500.html"), 500

    with app.app_context():
        init_db()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=Config.DEBUG, host="0.0.0.0", port=5000)
