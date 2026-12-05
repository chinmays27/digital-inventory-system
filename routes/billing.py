from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from routes.auth import login_required
from models.sale import (
    get_products_for_billing,
    create_sale_transaction,
    get_sale_invoice,
    get_recent_invoices,
)

billing_bp = Blueprint("billing", __name__, url_prefix="/billing")


@billing_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    products = get_products_for_billing()
    recent_invoices = get_recent_invoices(limit=10)

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        customer_phone = request.form.get("customer_phone", "").strip()
        payment_method = request.form.get("payment_method", "Cash").strip()
        discount_raw = request.form.get("discount_amount", "0").strip() or "0"

        product_ids = request.form.getlist("product_id[]")
        quantities = request.form.getlist("quantity[]")

        if not customer_name:
            flash("Please enter the customer name (or use 'Walk-in Customer').", "danger")
            return render_template(
                "billing.html",
                products=products,
                recent_invoices=recent_invoices,
            )

        if payment_method not in ("Cash", "UPI", "Card", "Other"):
            flash("Invalid payment method selected.", "danger")
            return render_template(
                "billing.html",
                products=products,
                recent_invoices=recent_invoices,
            )

        try:
            discount_amount = Decimal(discount_raw)
            if discount_amount < 0:
                raise ValueError
        except (InvalidOperation, ValueError):
            flash("Discount must be a valid non-negative number.", "danger")
            return render_template(
                "billing.html",
                products=products,
                recent_invoices=recent_invoices,
            )

        # Parse and merge duplicate product rows cleanly so total quantity is checked accurately
        merged_items = {}
        for pid_raw, qty_raw in zip(product_ids, quantities):
            pid_raw = pid_raw.strip()
            qty_raw = qty_raw.strip()
            if not pid_raw:
                continue
            try:
                pid = int(pid_raw)
                qty = int(qty_raw)
                if pid <= 0 or qty <= 0:
                    raise ValueError
            except ValueError:
                flash("All selected products must have a valid positive quantity.", "danger")
                return render_template(
                    "billing.html",
                    products=products,
                    recent_invoices=recent_invoices,
                )

            merged_items[pid] = merged_items.get(pid, 0) + qty

        if not merged_items:
            flash("Please select at least one product to generate a bill.", "danger")
            return render_template(
                "billing.html",
                products=products,
                recent_invoices=recent_invoices,
            )

        items_list = [{"product_id": pid, "quantity": qty} for pid, qty in merged_items.items()]

        ok, result = create_sale_transaction(
            customer_name=customer_name,
            customer_phone=customer_phone,
            payment_method=payment_method,
            discount_amount=discount_amount,
            items=items_list,
            user_id=session.get("user_id"),
        )

        if ok:
            flash("Invoice generated and inventory stock updated automatically!", "success")
            return redirect(url_for("billing.invoice", sale_id=result))

        flash(result, "danger")
        return render_template(
            "billing.html",
            products=products,
            recent_invoices=recent_invoices,
        )

    return render_template(
        "billing.html",
        products=products,
        recent_invoices=recent_invoices,
    )


@billing_bp.route("/invoice/<int:sale_id>")
@login_required
def invoice(sale_id):
    invoice_data = get_sale_invoice(sale_id)
    if not invoice_data:
        flash("Invoice not found.", "danger")
        return redirect(url_for("billing.index"))

    return render_template(
        "invoice.html",
        sale=invoice_data["sale"],
        items=invoice_data["items"],
    )