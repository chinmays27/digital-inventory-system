from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from routes.auth import login_required
from models.product import (
    get_all_categories,
    create_category,
    get_products,
    get_product_by_id,
    create_product,
    update_product,
    restock_product,
    delete_product,
    get_all_low_stock_products,
    get_recent_stock_movements,
)
inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


def _validate_product_form(form):
    """
    Validate and parse product form inputs.
    Returns (is_valid, cleaned_dict_or_error_message).
    """
    sku = form.get("sku", "").strip()
    product_name = form.get("product_name", "").strip()
    category_raw = form.get("category_id", "").strip()
    purchase_raw = form.get("purchase_price", "").strip()
    selling_raw = form.get("selling_price", "").strip()
    qty_raw = form.get("quantity_in_stock", "").strip()
    min_qty_raw = form.get("min_stock_level", "").strip()

    if not product_name:
        return False, "Product name is required."
    if len(product_name) > 150:
        return False, "Product name cannot exceed 150 characters."

    try:
        category_id = int(category_raw)
        if category_id <= 0:
            raise ValueError
    except ValueError:
        return False, "Please select a valid category."

    try:
        purchase_price = Decimal(purchase_raw)
        selling_price = Decimal(selling_raw)
        if purchase_price < 0 or selling_price < 0:
            return False, "Prices cannot be negative."
    except (InvalidOperation, ValueError):
        return False, "Please enter valid numeric values for Purchase Price and Selling Price."

    try:
        quantity_in_stock = int(qty_raw)
        min_stock_level = int(min_qty_raw)
        if quantity_in_stock < 0 or min_stock_level < 0:
            return False, "Stock quantities cannot be negative."
    except ValueError:
        return False, "Quantities must be whole numbers (0 or greater)."

    return True, {
        "sku": sku,
        "product_name": product_name,
        "category_id": category_id,
        "purchase_price": purchase_price,
        "selling_price": selling_price,
        "quantity_in_stock": quantity_in_stock,
        "min_stock_level": min_stock_level,
    }


@inventory_bp.route("/")
@login_required
def index():
    search_query = request.args.get("q", "").strip()
    category_raw = request.args.get("category_id", "").strip()

    selected_category = None
    if category_raw.isdigit():
        selected_category = int(category_raw)

    products = get_products(search_query=search_query, category_id=selected_category)
    categories = get_all_categories()

    return render_template(
        "inventory.html",
        products=products,
        categories=categories,
        search_query=search_query,
        selected_category=selected_category,
    )


@inventory_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_product():
    categories = get_all_categories()

    if request.method == "POST":
        is_valid, result = _validate_product_form(request.form)
        if not is_valid:
            flash(result, "danger")
            return render_template(
                "add_product.html",
                categories=categories,
                form_data=request.form,
            )

        ok, msg = create_product(
            sku=result["sku"],
            product_name=result["product_name"],
            category_id=result["category_id"],
            purchase_price=result["purchase_price"],
            selling_price=result["selling_price"],
            quantity_in_stock=result["quantity_in_stock"],
            min_stock_level=result["min_stock_level"],
            user_id=session.get("user_id"),
        )
        flash(msg, "success" if ok else "danger")
        if ok:
            return redirect(url_for("inventory.index"))

        return render_template(
            "add_product.html",
            categories=categories,
            form_data=request.form,
        )

    return render_template("add_product.html", categories=categories, form_data={})


@inventory_bp.route("/edit/<int:product_id>", methods=["GET", "POST"])
@login_required
def edit_product(product_id):
    product = get_product_by_id(product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("inventory.index"))

    categories = get_all_categories()

    if request.method == "POST":
        is_valid, result = _validate_product_form(request.form)
        if not is_valid:
            flash(result, "danger")
            return render_template(
                "edit_product.html",
                product=product,
                categories=categories,
                form_data=request.form,
            )

        ok, msg = update_product(
            product_id=product_id,
            sku=result["sku"],
            product_name=result["product_name"],
            category_id=result["category_id"],
            purchase_price=result["purchase_price"],
            selling_price=result["selling_price"],
            quantity_in_stock=result["quantity_in_stock"],
            min_stock_level=result["min_stock_level"],
            user_id=session.get("user_id"),
        )
        flash(msg, "success" if ok else "danger")
        if ok:
            return redirect(url_for("inventory.index"))

        return render_template(
            "edit_product.html",
            product=product,
            categories=categories,
            form_data=request.form,
        )

    return render_template(
        "edit_product.html",
        product=product,
        categories=categories,
        form_data=product,
    )


@inventory_bp.route("/restock/<int:product_id>", methods=["POST"])
@login_required
def restock(product_id):
    qty_raw = request.form.get("add_quantity", "").strip()
    note = request.form.get("note", "").strip()

    try:
        add_qty = int(qty_raw)
        if add_qty <= 0:
            raise ValueError
    except ValueError:
        flash("Restock quantity must be a positive whole number (1 or more).", "danger")
        return redirect(url_for("inventory.index"))

    ok, msg = restock_product(product_id, add_qty, note, user_id=session.get("user_id"))
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/delete/<int:product_id>", methods=["POST"])
@login_required
def delete(product_id):
    ok, msg = delete_product(product_id)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/categories/add", methods=["POST"])
@login_required
def add_category():
    category_name = request.form.get("category_name", "").strip()
    description = request.form.get("description", "").strip()

    if not category_name:
        flash("Category name is required.", "danger")
        return redirect(url_for("inventory.index"))

    ok, msg = create_category(category_name, description)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory.index"))

@inventory_bp.route("/low-stock")
@login_required
def low_stock():
    low_stock_products = get_all_low_stock_products()
    out_of_stock_count = sum(1 for p in low_stock_products if p["quantity_in_stock"] == 0)
    low_only_count = len(low_stock_products) - out_of_stock_count
    stock_movements = get_recent_stock_movements(limit=20)

    return render_template(
        "low_stock.html",
        low_stock_products=low_stock_products,
        out_of_stock_count=out_of_stock_count,
        low_only_count=low_only_count,
        stock_movements=stock_movements,
    )


@inventory_bp.route("/low-stock/restock/<int:product_id>", methods=["POST"])
@login_required
def restock_from_alerts(product_id):
    qty_raw = request.form.get("add_quantity", "").strip()
    note = request.form.get("note", "").strip()

    try:
        add_qty = int(qty_raw)
        if add_qty <= 0:
            raise ValueError
    except ValueError:
        flash("Restock quantity must be a positive whole number (1 or more).", "danger")
        return redirect(url_for("inventory.low_stock"))

    ok, msg = restock_product(product_id, add_qty, note, user_id=session.get("user_id"))
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory.low_stock"))