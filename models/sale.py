from datetime import date, timedelta
from decimal import Decimal
from mysql.connector import Error
from database import get_db_connection


# ----------------------------------------------------------------------------
# Dashboard Analytics Queries (Phase 5)
# ----------------------------------------------------------------------------

def get_dashboard_sales_stats():
    """Fetch total sales, today's sales, monthly sales, and total transaction count."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                COALESCE(SUM(grand_total), 0) AS total_sales,
                COALESCE(SUM(CASE WHEN DATE(sale_date) = CURDATE() THEN grand_total ELSE 0 END), 0) AS today_sales,
                COALESCE(SUM(
                    CASE
                        WHEN YEAR(sale_date) = YEAR(CURDATE())
                         AND MONTH(sale_date) = MONTH(CURDATE())
                        THEN grand_total
                        ELSE 0
                    END
                ), 0) AS monthly_sales,
                COUNT(*) AS total_transactions
            FROM sales
            """
        )
        row = cursor.fetchone()
        return {
            "total_sales": float(row["total_sales"]),
            "today_sales": float(row["today_sales"]),
            "monthly_sales": float(row["monthly_sales"]),
            "total_transactions": int(row["total_transactions"]),
        }
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_recent_transactions(limit=6):
    """Fetch the most recent bills along with the staff/owner name who created them."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                s.sale_id,
                s.invoice_number,
                s.customer_name,
                s.grand_total,
                s.payment_method,
                s.sale_date,
                u.full_name AS billed_by
            FROM sales s
            INNER JOIN users u ON s.user_id = u.user_id
            ORDER BY s.sale_date DESC
            LIMIT %s
            """,
            (limit,),
        )
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_last_7_days_sales_chart():
    """Fetch daily sales totals for the last 7 days (padded with 0.0 for empty days)."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                DATE(sale_date) AS sale_day,
                COALESCE(SUM(grand_total), 0) AS daily_total
            FROM sales
            WHERE sale_date >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
            GROUP BY DATE(sale_date)
            ORDER BY sale_day ASC
            """
        )
        rows = cursor.fetchall()
        sales_by_day = {row["sale_day"]: float(row["daily_total"]) for row in rows}

        labels = []
        values = []
        start_day = date.today() - timedelta(days=6)
        for i in range(7):
            current_day = start_day + timedelta(days=i)
            labels.append(current_day.strftime("%d %b"))
            values.append(sales_by_day.get(current_day, 0.0))

        return {"labels": labels, "values": values}
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


# ----------------------------------------------------------------------------
# Billing & Transactional Invoice Queries (Phase 7)
# ----------------------------------------------------------------------------

def get_products_for_billing():
    """Fetch all active products with price and live stock for the billing dropdown."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                p.product_id,
                p.sku,
                p.product_name,
                c.category_name,
                p.selling_price,
                p.quantity_in_stock
            FROM products p
            INNER JOIN categories c ON p.category_id = c.category_id
            WHERE p.is_active = 1
            ORDER BY p.product_name ASC
            """
        )
        rows = cursor.fetchall()
        # Convert Decimal to float for safe JSON embedding in JavaScript
        for r in rows:
            r["selling_price"] = float(r["selling_price"])
            r["quantity_in_stock"] = int(r["quantity_in_stock"])
        return rows
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def _generate_invoice_number(cursor):
    """
    Generate a unique sequential invoice number for today: INV-YYYYMMDD-0001.
    Runs inside the active billing transaction.
    """
    today_prefix = f"INV-{date.today().strftime('%Y%m%d')}-"
    cursor.execute(
        """
        SELECT invoice_number
        FROM sales
        WHERE invoice_number LIKE %s
        ORDER BY sale_id DESC
        LIMIT 1
        """,
        (f"{today_prefix}%",),
    )
    last_row = cursor.fetchone()
    if last_row:
        last_seq = int(last_row["invoice_number"].split("-")[-1])
        next_seq = last_seq + 1
    else:
        next_seq = 1
    return f"{today_prefix}{next_seq:04d}"


def create_sale_transaction(
    customer_name,
    customer_phone,
    payment_method,
    discount_amount,
    items,
    user_id,
):
    """
    Complete a sale inside a strict MySQL ACID transaction:
    1. Lock product rows (FOR UPDATE) and verify requested quantities <= available stock.
    2. Calculate subtotal and grand total using live database prices.
    3. Link/create customer record when appropriate.
    4. Generate unique invoice number and insert into `sales`.
    5. Insert each item into `sale_items`, deduct stock in `products`,
       and insert audit logs into `stock_movements`.
    Returns (True, sale_id) on success, or (False, error_message) on failure.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        conn.start_transaction()
        cursor = conn.cursor(dictionary=True)

        validated_items = []
        subtotal = Decimal("0.00")

        # Step 1: Lock and validate every product in the bill
        for item in items:
            product_id = item["product_id"]
            qty = item["quantity"]

            if qty <= 0:
                conn.rollback()
                return False, "Item quantity must be at least 1."

            cursor.execute(
                """
                SELECT product_id, product_name, purchase_price, selling_price, quantity_in_stock
                FROM products
                WHERE product_id = %s AND is_active = 1
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                conn.rollback()
                return False, f"Selected product (ID #{product_id}) was not found."

            available_qty = int(product["quantity_in_stock"])
            if qty > available_qty:
                conn.rollback()
                return False, (
                    f"Insufficient stock for '{product['product_name']}'. "
                    f"Available: {available_qty}, Requested: {qty}."
                )

            unit_price = Decimal(str(product["selling_price"]))
            purchase_price = Decimal(str(product["purchase_price"]))
            line_total = unit_price * qty
            subtotal += line_total

            validated_items.append({
                "product_id": product_id,
                "product_name": product["product_name"],
                "quantity": qty,
                "old_stock": available_qty,
                "new_stock": available_qty - qty,
                "purchase_price_at_sale": purchase_price,
                "unit_price": unit_price,
                "line_total": line_total,
            })

        # Step 2: Validate discount & grand total
        discount = Decimal(str(discount_amount))
        if discount < 0:
            conn.rollback()
            return False, "Discount cannot be negative."
        if discount > subtotal:
            conn.rollback()
            return False, "Discount cannot exceed the bill subtotal."

        grand_total = subtotal - discount

        # Step 3: Resolve or create customer record
        clean_name = customer_name.strip() if customer_name.strip() else "Walk-in Customer"
        clean_phone = customer_phone.strip() if customer_phone and customer_phone.strip() else None

        customer_id = None
        if clean_phone:
            cursor.execute(
                "SELECT customer_id FROM customers WHERE phone = %s LIMIT 1",
                (clean_phone,),
            )
            existing_cust = cursor.fetchone()
            if existing_cust:
                customer_id = existing_cust["customer_id"]
            else:
                cursor.execute(
                    "INSERT INTO customers (customer_name, phone) VALUES (%s, %s)",
                    (clean_name, clean_phone),
                )
                customer_id = cursor.lastrowid
        else:
            cursor.execute(
                "SELECT customer_id FROM customers WHERE LOWER(customer_name) = LOWER(%s) LIMIT 1",
                (clean_name,),
            )
            existing_cust = cursor.fetchone()
            if existing_cust:
                customer_id = existing_cust["customer_id"]

        # Step 4: Generate unique invoice number & insert into sales
        invoice_number = _generate_invoice_number(cursor)
        cursor.execute(
            """
            INSERT INTO sales
                (invoice_number, customer_id, customer_name, user_id,
                 subtotal, discount_amount, tax_amount, grand_total, payment_method)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                invoice_number,
                customer_id,
                clean_name,
                user_id,
                subtotal,
                discount,
                Decimal("0.00"),
                grand_total,
                payment_method,
            ),
        )
        sale_id = cursor.lastrowid

        # Step 5: Insert sale_items, deduct stock, and record stock_movements
        for line in validated_items:
            cursor.execute(
                """
                INSERT INTO sale_items
                    (sale_id, product_id, quantity, purchase_price_at_sale, unit_price, line_total)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    sale_id,
                    line["product_id"],
                    line["quantity"],
                    line["purchase_price_at_sale"],
                    line["unit_price"],
                    line["line_total"],
                ),
            )

            cursor.execute(
                "UPDATE products SET quantity_in_stock = %s WHERE product_id = %s",
                (line["new_stock"], line["product_id"]),
            )

            cursor.execute(
                """
                INSERT INTO stock_movements
                    (product_id, user_id, movement_type, quantity_change,
                     previous_quantity, new_quantity, reference_note)
                VALUES (%s, %s, 'SALE', %s, %s, %s, %s)
                """,
                (
                    line["product_id"],
                    user_id,
                    -line["quantity"],
                    line["old_stock"],
                    line["new_stock"],
                    f"Sold via {invoice_number}",
                ),
            )

        conn.commit()
        return True, sale_id
    except Error as e:
        if conn:
            conn.rollback()
        return False, f"Billing transaction failed: {e}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_sale_invoice(sale_id):
    """Fetch complete invoice header and line items for printing/viewing."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                s.sale_id,
                s.invoice_number,
                s.customer_name,
                s.subtotal,
                s.discount_amount,
                s.tax_amount,
                s.grand_total,
                s.payment_method,
                s.sale_date,
                u.full_name AS billed_by,
                c.phone AS customer_phone
            FROM sales s
            INNER JOIN users u ON s.user_id = u.user_id
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            WHERE s.sale_id = %s
            """,
            (sale_id,),
        )
        sale = cursor.fetchone()
        if not sale:
            return None

        cursor.execute(
            """
            SELECT
                si.sale_item_id,
                si.product_id,
                p.product_name,
                p.sku,
                si.quantity,
                si.unit_price,
                si.line_total
            FROM sale_items si
            INNER JOIN products p ON si.product_id = p.product_id
            WHERE si.sale_id = %s
            ORDER BY si.sale_item_id ASC
            """,
            (sale_id,),
        )
        items = cursor.fetchall()
        return {"sale": sale, "items": items}
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_recent_invoices(limit=10):
    """Fetch recent invoices for quick access on the Billing page."""
    return get_recent_transactions(limit=limit)

# ----------------------------------------------------------------------------
# Sales Reports & Profit/Loss Analytics Queries (Phase 9)
# ----------------------------------------------------------------------------

def _query_summary_for_where(cursor, where_sql="", params=()):
    """
    Helper that computes accurate revenue, COGS, profit, and transaction count.
    Aggregates sale_items per sale_id first so multi-item bills never multiply grand_total.
    """
    sql = f"""
        SELECT
            COALESCE(SUM(s.grand_total), 0) AS total_revenue,
            COALESCE(SUM(s.discount_amount), 0) AS total_discount,
            COALESCE(SUM(si_agg.total_cost), 0) AS total_cost,
            COUNT(s.sale_id) AS transaction_count
        FROM sales s
        INNER JOIN (
            SELECT sale_id, SUM(quantity * purchase_price_at_sale) AS total_cost
            FROM sale_items
            GROUP BY sale_id
        ) si_agg ON s.sale_id = si_agg.sale_id
        {where_sql}
    """
    cursor.execute(sql, params)
    row = cursor.fetchone()
    revenue = float(row["total_revenue"])
    cost = float(row["total_cost"])
    profit = revenue - cost
    margin_pct = (profit / revenue * 100.0) if revenue > 0 else 0.0

    return {
        "total_revenue": revenue,
        "total_discount": float(row["total_discount"]),
        "total_cost": cost,
        "estimated_profit": profit,
        "profit_margin_pct": margin_pct,
        "transaction_count": int(row["transaction_count"]),
    }


def get_period_sales_summary():
    """Return Daily (Today), Weekly (Last 7 Days), Monthly, and All-Time summaries."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        daily = _query_summary_for_where(
            cursor, "WHERE DATE(s.sale_date) = CURDATE()"
        )
        weekly = _query_summary_for_where(
            cursor, "WHERE DATE(s.sale_date) >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)"
        )
        monthly = _query_summary_for_where(
            cursor,
            "WHERE YEAR(s.sale_date) = YEAR(CURDATE()) AND MONTH(s.sale_date) = MONTH(CURDATE())",
        )
        overall = _query_summary_for_where(cursor)

        return {
            "daily": daily,
            "weekly": weekly,
            "monthly": monthly,
            "overall": overall,
        }
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def _build_date_where(start_date=None, end_date=None, alias="s"):
    """Build reusable SQL WHERE clause and parameter tuple for optional date filters."""
    clauses = []
    params = []
    if start_date:
        clauses.append(f"DATE({alias}.sale_date) >= %s")
        params.append(start_date)
    if end_date:
        clauses.append(f"DATE({alias}.sale_date) <= %s")
        params.append(end_date)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, tuple(params)


def get_filtered_report_summary(start_date=None, end_date=None):
    """Return Revenue, Cost, Estimated Profit/Loss, and Transaction Count for a date range."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        where_sql, params = _build_date_where(start_date, end_date, alias="s")
        return _query_summary_for_where(cursor, where_sql, params)
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_product_wise_sales(start_date=None, end_date=None):
    """
    Return product-wise units sold, gross revenue, purchase cost, and estimated profit,
    sorted by units sold descending (best-selling products first).
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        where_sql, params = _build_date_where(start_date, end_date, alias="s")

        sql = f"""
            SELECT
                p.product_id,
                p.sku,
                p.product_name,
                c.category_name,
                SUM(si.quantity) AS units_sold,
                COALESCE(SUM(si.line_total), 0) AS gross_revenue,
                COALESCE(SUM(si.quantity * si.purchase_price_at_sale), 0) AS total_cost,
                COALESCE(SUM(si.line_total - (si.quantity * si.purchase_price_at_sale)), 0) AS estimated_profit
            FROM sale_items si
            INNER JOIN sales s ON si.sale_id = s.sale_id
            INNER JOIN products p ON si.product_id = p.product_id
            INNER JOIN categories c ON p.category_id = c.category_id
            {where_sql}
            GROUP BY p.product_id, p.sku, p.product_name, c.category_name
            ORDER BY units_sold DESC, gross_revenue DESC
        """
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        for r in rows:
            r["units_sold"] = int(r["units_sold"])
            r["gross_revenue"] = float(r["gross_revenue"])
            r["total_cost"] = float(r["total_cost"])
            r["estimated_profit"] = float(r["estimated_profit"])
        return rows
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_sales_trend_for_range(start_date=None, end_date=None):
    """Return daily revenue and estimated profit series for Chart.js."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        where_sql, params = _build_date_where(start_date, end_date, alias="s")

        sql = f"""
            SELECT
                DATE(s.sale_date) AS sale_day,
                COALESCE(SUM(s.grand_total), 0) AS revenue,
                COALESCE(SUM(s.grand_total - si_agg.total_cost), 0) AS profit
            FROM sales s
            INNER JOIN (
                SELECT sale_id, SUM(quantity * purchase_price_at_sale) AS total_cost
                FROM sale_items
                GROUP BY sale_id
            ) si_agg ON s.sale_id = si_agg.sale_id
            {where_sql}
            GROUP BY DATE(s.sale_date)
            ORDER BY sale_day ASC
        """
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        return {
            "labels": [r["sale_day"].strftime("%d %b %Y") for r in rows],
            "revenue": [float(r["revenue"]) for r in rows],
            "profit": [float(r["profit"]) for r in rows],
        }
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_filtered_invoices(start_date=None, end_date=None, limit=50):
    """Return matching invoices along with estimated profit per invoice."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        where_sql, params = _build_date_where(start_date, end_date, alias="s")

        sql = f"""
            SELECT
                s.sale_id,
                s.invoice_number,
                s.customer_name,
                s.payment_method,
                s.subtotal,
                s.discount_amount,
                s.grand_total,
                (s.grand_total - si_agg.total_cost) AS estimated_profit,
                s.sale_date,
                u.full_name AS billed_by
            FROM sales s
            INNER JOIN users u ON s.user_id = u.user_id
            INNER JOIN (
                SELECT sale_id, SUM(quantity * purchase_price_at_sale) AS total_cost
                FROM sale_items
                GROUP BY sale_id
            ) si_agg ON s.sale_id = si_agg.sale_id
            {where_sql}
            ORDER BY s.sale_date DESC
            LIMIT %s
        """
        cursor.execute(sql, params + (limit,))
        rows = cursor.fetchall()
        for r in rows:
            r["grand_total"] = float(r["grand_total"])
            r["estimated_profit"] = float(r["estimated_profit"])
        return rows
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()