from datetime import date, datetime, timedelta
from flask import Blueprint, render_template, request, flash
from routes.auth import login_required
from models.sale import (
    get_period_sales_summary,
    get_filtered_report_summary,
    get_product_wise_sales,
    get_sales_trend_for_range,
    get_filtered_invoices,
)

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


@reports_bp.route("/")
@login_required
def index():
    today = date.today()
    preset = request.args.get("preset", "").strip()
    start_raw = request.args.get("start_date", "").strip()
    end_raw = request.args.get("end_date", "").strip()

    start_date = None
    end_date = None
    active_label = "All Time"

    if preset == "today":
        start_date = today
        end_date = today
        active_label = "Today (" + today.strftime("%d %b %Y") + ")"
    elif preset == "week":
        start_date = today - timedelta(days=6)
        end_date = today
        active_label = "Last 7 Days"
    elif preset == "month":
        start_date = today.replace(day=1)
        end_date = today
        active_label = today.strftime("%B %Y")
    elif preset == "all" or (not preset and not start_raw and not end_raw):
        preset = "all"
        active_label = "All Time"
    else:
        preset = "custom"
        try:
            if start_raw:
                start_date = datetime.strptime(start_raw, "%Y-%m-%d").date()
            if end_raw:
                end_date = datetime.strptime(end_raw, "%Y-%m-%d").date()
            if start_date and end_date and start_date > end_date:
                flash("Start date cannot be after End date. Dates have been swapped.", "warning")
                start_date, end_date = end_date, start_date
            active_label = f"{start_date or 'Beginning'} to {end_date or 'Today'}"
        except ValueError:
            flash("Invalid date format provided. Showing All Time report.", "danger")
            preset = "all"
            start_date = None
            end_date = None

    period_overview = get_period_sales_summary()
    filtered_summary = get_filtered_report_summary(start_date, end_date)
    product_sales = get_product_wise_sales(start_date, end_date)
    trend_series = get_sales_trend_for_range(start_date, end_date)
    invoices = get_filtered_invoices(start_date, end_date)

    top_5 = product_sales[:5]
    chart_payload = {
        "trend": trend_series,
        "top_products": {
            "labels": [p["product_name"] for p in top_5],
            "units": [p["units_sold"] for p in top_5],
        },
    }

    return render_template(
        "reports.html",
        preset=preset,
        active_label=active_label,
        start_date_str=start_date.strftime("%Y-%m-%d") if start_date else "",
        end_date_str=end_date.strftime("%Y-%m-%d") if end_date else "",
        period_overview=period_overview,
        filtered_summary=filtered_summary,
        product_sales=product_sales,
        invoices=invoices,
        chart_payload=chart_payload,
    )