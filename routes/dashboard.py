from flask import Blueprint, render_template
from routes.auth import login_required
from models.product import (
    get_dashboard_inventory_stats,
    get_low_stock_preview,
    get_stock_by_category,
)
from models.sale import (
    get_dashboard_sales_stats,
    get_recent_transactions,
    get_last_7_days_sales_chart,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    inv_stats = get_dashboard_inventory_stats()
    sales_stats = get_dashboard_sales_stats()
    low_stock_items = get_low_stock_preview(limit=6)
    recent_sales = get_recent_transactions(limit=6)

    chart_payload = {
        "sales_7_days": get_last_7_days_sales_chart(),
        "stock_by_category": get_stock_by_category(),
    }

    return render_template(
        "dashboard.html",
        inv_stats=inv_stats,
        sales_stats=sales_stats,
        low_stock_items=low_stock_items,
        recent_sales=recent_sales,
        chart_payload=chart_payload,
    )