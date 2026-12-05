from routes.reports import reports_bp
from models.product import get_dashboard_inventory_stats
from routes.billing import billing_bp
from flask import Flask, redirect, url_for, session, jsonify, render_template
from config import Config
from database import test_db_connection
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.inventory import inventory_bp


def create_app():
    """Application factory that creates and configures the Flask app."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register modular Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(reports_bp)

    # Make app_name and currency_symbol available in every HTML template
    @app.context_processor
    @app.context_processor
    def inject_globals():
        low_stock_count = 0
        if "user_id" in session:
            try:
                low_stock_count = get_dashboard_inventory_stats()["low_stock_count"]
            except Exception:
                low_stock_count = 0
        return {
            "app_name": Config.APP_NAME,
            "currency_symbol": Config.CURRENCY_SYMBOL,
            "sidebar_low_stock_count": low_stock_count,
        }

    @app.route("/")
    def home():
        if "user_id" in session:
            return redirect(url_for("dashboard.index"))
        return redirect(url_for("auth.login"))

    @app.route("/health")
    def health():
        db_ok, result = test_db_connection()
        status_code = 200 if db_ok else 500
        return jsonify({"status": "ok" if db_ok else "error", "details": result}), status_code

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html"), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)