from decimal import Decimal
from database import get_db_connection
from models.product import create_product, get_products, get_product_by_id, get_all_low_stock_products
from models.sale import create_sale_transaction, get_sale_invoice


def _get_admin_user_id():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT user_id FROM users WHERE username = 'admin' LIMIT 1")
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row["user_id"]


def test_billing_oversell_prevention_and_valid_transaction():
    """
    Verify:
    1. Requesting more than available stock is rejected and rolls back cleanly.
    2. A valid bill creates the invoice, deducts stock, triggers low-stock alert,
       and computes exact invoice totals.
    """
    test_sku = "PYTEST-BILL-001"
    admin_id = _get_admin_user_id()
    product_id = None
    sale_id = None

    try:
        # Create test product with 10 units and min_stock_level = 4
        ok, _ = create_product(
            sku=test_sku,
            product_name="Pytest Billing Widget",
            category_id=2,
            purchase_price=Decimal("100.00"),
            selling_price=Decimal("150.00"),
            quantity_in_stock=10,
            min_stock_level=4,
            user_id=admin_id,
        )
        assert ok is True
        product_id = get_products(search_query=test_sku)[0]["product_id"]

        # 1. Over-selling check (request 25 when only 10 exist)
        ok_over, err_msg = create_sale_transaction(
            customer_name="Pytest Customer",
            customer_phone="",
            payment_method="Cash",
            discount_amount=Decimal("0.00"),
            items=[{"product_id": product_id, "quantity": 25}],
            user_id=admin_id,
        )
        assert ok_over is False
        assert "Insufficient stock" in err_msg
        # Confirm stock remained untouched at 10
        assert get_product_by_id(product_id)["quantity_in_stock"] == 10

        # 2. Valid bill (sell 7 units -> leaves 3 units, which is <= min_stock_level 4)
        ok_sale, result = create_sale_transaction(
            customer_name="Pytest Customer",
            customer_phone="9999988888",
            payment_method="UPI",
            discount_amount=Decimal("50.00"),
            items=[{"product_id": product_id, "quantity": 7}],
            user_id=admin_id,
        )
        assert ok_sale is True, result
        sale_id = result

        # Verify automatic stock deduction: 10 - 7 = 3
        updated_prod = get_product_by_id(product_id)
        assert updated_prod["quantity_in_stock"] == 3

        # Verify low-stock alert triggered automatically
        low_ids = [p["product_id"] for p in get_all_low_stock_products()]
        assert product_id in low_ids

        # Verify invoice subtotal (7 * 150 = 1050) and grand total (1050 - 50 = 1000)
        invoice = get_sale_invoice(sale_id)
        assert invoice is not None
        assert float(invoice["sale"]["subtotal"]) == 1050.00
        assert float(invoice["sale"]["grand_total"]) == 1000.00

    finally:
        # Clean up test records in reverse foreign-key order
        conn = get_db_connection()
        cur = conn.cursor()
        if product_id is not None:
            cur.execute("DELETE FROM stock_movements WHERE product_id = %s", (product_id,))
        if sale_id is not None:
            cur.execute("DELETE FROM sale_items WHERE sale_id = %s", (sale_id,))
            cur.execute("DELETE FROM sales WHERE sale_id = %s", (sale_id,))
        if product_id is not None:
            cur.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
        cur.execute("DELETE FROM customers WHERE phone = '9999988888'")
        conn.commit()
        cur.close()
        conn.close()