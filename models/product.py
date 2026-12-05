from mysql.connector import Error
from database import get_db_connection


# ----------------------------------------------------------------------------
# Dashboard Analytics Queries (Phase 5)
# ----------------------------------------------------------------------------

def get_dashboard_inventory_stats():
    """Fetch overall inventory KPIs from MySQL for active products."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_products,
                COALESCE(SUM(quantity_in_stock), 0) AS total_stock,
                COALESCE(SUM(CASE WHEN quantity_in_stock <= min_stock_level THEN 1 ELSE 0 END), 0) AS low_stock_count,
                COALESCE(SUM(CASE WHEN quantity_in_stock = 0 THEN 1 ELSE 0 END), 0) AS out_of_stock_count
            FROM products
            WHERE is_active = 1
            """
        )
        row = cursor.fetchone()
        return {
            "total_products": int(row["total_products"]),
            "total_stock": int(row["total_stock"]),
            "low_stock_count": int(row["low_stock_count"]),
            "out_of_stock_count": int(row["out_of_stock_count"]),
        }
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_low_stock_preview(limit=6):
    """Fetch top low-stock and out-of-stock active products for the dashboard alert widget."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                p.product_id,
                p.product_name,
                c.category_name,
                p.quantity_in_stock,
                p.min_stock_level
            FROM products p
            INNER JOIN categories c ON p.category_id = c.category_id
            WHERE p.is_active = 1 AND p.quantity_in_stock <= p.min_stock_level
            ORDER BY p.quantity_in_stock ASC, p.product_name ASC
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


def get_stock_by_category():
    """Fetch total available stock grouped by category for Chart.js."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                c.category_name,
                COALESCE(SUM(p.quantity_in_stock), 0) AS total_qty
            FROM categories c
            LEFT JOIN products p ON c.category_id = p.category_id AND p.is_active = 1
            GROUP BY c.category_id, c.category_name
            ORDER BY c.category_name ASC
            """
        )
        rows = cursor.fetchall()
        return {
            "labels": [r["category_name"] for r in rows],
            "values": [int(r["total_qty"]) for r in rows],
        }
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


# ----------------------------------------------------------------------------
# Category Queries (Phase 6)
# ----------------------------------------------------------------------------

def get_all_categories():
    """Fetch all product categories ordered alphabetically."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT category_id, category_name, description FROM categories ORDER BY category_name ASC"
        )
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def create_category(category_name, description=""):
    """Insert a new category. Returns (True, message) or (False, error_message)."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT category_id FROM categories WHERE LOWER(category_name) = LOWER(%s)",
            (category_name,),
        )
        if cursor.fetchone():
            return False, f"Category '{category_name}' already exists."

        cursor.execute(
            "INSERT INTO categories (category_name, description) VALUES (%s, %s)",
            (category_name, description if description else None),
        )
        conn.commit()
        return True, f"Category '{category_name}' added successfully."
    except Error as e:
        if conn:
            conn.rollback()
        return False, f"Database error: {e}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


# ----------------------------------------------------------------------------
# Product CRUD & Stock Management Queries (Phase 6)
# ----------------------------------------------------------------------------

def get_products(search_query="", category_id=None):
    """
    Fetch all active products with optional search (ID, Name, or SKU) and category filter.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
            SELECT
                p.product_id,
                p.sku,
                p.product_name,
                p.category_id,
                c.category_name,
                p.purchase_price,
                p.selling_price,
                p.quantity_in_stock,
                p.min_stock_level,
                p.updated_at
            FROM products p
            INNER JOIN categories c ON p.category_id = c.category_id
            WHERE p.is_active = 1
        """
        params = []

        if search_query:
            sql += " AND (p.product_name LIKE %s OR p.sku LIKE %s OR CAST(p.product_id AS CHAR) = %s)"
            like_term = f"%{search_query}%"
            params.extend([like_term, like_term, search_query])

        if category_id:
            sql += " AND p.category_id = %s"
            params.append(category_id)

        sql += " ORDER BY p.product_id DESC"

        cursor.execute(sql, tuple(params))
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_product_by_id(product_id):
    """Fetch a single active product by product_id."""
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
                p.category_id,
                c.category_name,
                p.purchase_price,
                p.selling_price,
                p.quantity_in_stock,
                p.min_stock_level
            FROM products p
            INNER JOIN categories c ON p.category_id = c.category_id
            WHERE p.product_id = %s AND p.is_active = 1
            """,
            (product_id,),
        )
        return cursor.fetchone()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def create_product(
    sku,
    product_name,
    category_id,
    purchase_price,
    selling_price,
    quantity_in_stock,
    min_stock_level,
    user_id=None,
):
    """
    Add a new product to MySQL and record INITIAL stock movement if quantity > 0.
    Uses a database transaction so both product and stock log stay in sync.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        clean_sku = sku.strip() if sku and sku.strip() else None
        if clean_sku:
            cursor.execute("SELECT product_id FROM products WHERE sku = %s", (clean_sku,))
            if cursor.fetchone():
                return False, f"SKU '{clean_sku}' already exists. Please use a unique SKU."

        cursor.execute(
            """
            INSERT INTO products
                (sku, product_name, category_id, purchase_price, selling_price, quantity_in_stock, min_stock_level)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                clean_sku,
                product_name,
                category_id,
                purchase_price,
                selling_price,
                quantity_in_stock,
                min_stock_level,
            ),
        )
        new_product_id = cursor.lastrowid

        if quantity_in_stock > 0:
            cursor.execute(
                """
                INSERT INTO stock_movements
                    (product_id, user_id, movement_type, quantity_change, previous_quantity, new_quantity, reference_note)
                VALUES (%s, %s, 'INITIAL', %s, 0, %s, 'Initial stock on product creation')
                """,
                (new_product_id, user_id, quantity_in_stock, quantity_in_stock),
            )

        conn.commit()
        return True, f"Product '{product_name}' added successfully (ID #{new_product_id})."
    except Error as e:
        if conn:
            conn.rollback()
        return False, f"Database error: {e}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def update_product(
    product_id,
    sku,
    product_name,
    category_id,
    purchase_price,
    selling_price,
    quantity_in_stock,
    min_stock_level,
    user_id=None,
):
    """
    Update an existing product's details.
    If quantity_in_stock changed, records an ADJUSTMENT entry in stock_movements.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT product_id, quantity_in_stock FROM products WHERE product_id = %s AND is_active = 1 FOR UPDATE",
            (product_id,),
        )
        existing = cursor.fetchone()
        if not existing:
            return False, "Product not found."

        clean_sku = sku.strip() if sku and sku.strip() else None
        if clean_sku:
            cursor.execute(
                "SELECT product_id FROM products WHERE sku = %s AND product_id != %s",
                (clean_sku, product_id),
            )
            if cursor.fetchone():
                return False, f"SKU '{clean_sku}' is already assigned to another product."

        old_qty = int(existing["quantity_in_stock"])
        qty_diff = quantity_in_stock - old_qty

        cursor.execute(
            """
            UPDATE products
            SET sku = %s,
                product_name = %s,
                category_id = %s,
                purchase_price = %s,
                selling_price = %s,
                quantity_in_stock = %s,
                min_stock_level = %s
            WHERE product_id = %s
            """,
            (
                clean_sku,
                product_name,
                category_id,
                purchase_price,
                selling_price,
                quantity_in_stock,
                min_stock_level,
                product_id,
            ),
        )

        if qty_diff != 0:
            cursor.execute(
                """
                INSERT INTO stock_movements
                    (product_id, user_id, movement_type, quantity_change, previous_quantity, new_quantity, reference_note)
                VALUES (%s, %s, 'ADJUSTMENT', %s, %s, %s, 'Manual edit from Inventory page')
                """,
                (product_id, user_id, qty_diff, old_qty, quantity_in_stock),
            )

        conn.commit()
        return True, f"Product '{product_name}' updated successfully."
    except Error as e:
        if conn:
            conn.rollback()
        return False, f"Database error: {e}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def restock_product(product_id, add_quantity, note="", user_id=None):
    """
    Add newly received stock to an existing product and log RESTOCK in stock_movements.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT product_name, quantity_in_stock FROM products WHERE product_id = %s AND is_active = 1 FOR UPDATE",
            (product_id,),
        )
        product = cursor.fetchone()
        if not product:
            return False, "Product not found."

        prev_qty = int(product["quantity_in_stock"])
        new_qty = prev_qty + add_quantity

        cursor.execute(
            "UPDATE products SET quantity_in_stock = %s WHERE product_id = %s",
            (new_qty, product_id),
        )

        cursor.execute(
            """
            INSERT INTO stock_movements
                (product_id, user_id, movement_type, quantity_change, previous_quantity, new_quantity, reference_note)
            VALUES (%s, %s, 'RESTOCK', %s, %s, %s, %s)
            """,
            (
                product_id,
                user_id,
                add_quantity,
                prev_qty,
                new_qty,
                note.strip() if note and note.strip() else "New stock received",
            ),
        )

        conn.commit()
        return True, f"Restocked '{product['product_name']}': {prev_qty} → {new_qty} units."
    except Error as e:
        if conn:
            conn.rollback()
        return False, f"Database error: {e}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def delete_product(product_id):
    """
    Delete a product safely.
    - If the product has NO sales history, permanently delete it.
    - If the product has past sales in sale_items, archive it (is_active = 0)
      so past invoices and profit reports remain accurate.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT product_name FROM products WHERE product_id = %s AND is_active = 1",
            (product_id,),
        )
        product = cursor.fetchone()
        if not product:
            return False, "Product not found."

        cursor.execute(
            "SELECT COUNT(*) AS sale_count FROM sale_items WHERE product_id = %s",
            (product_id,),
        )
        sale_count = int(cursor.fetchone()["sale_count"])

        if sale_count > 0:
            cursor.execute(
                "UPDATE products SET is_active = 0 WHERE product_id = %s",
                (product_id,),
            )
            conn.commit()
            return True, (
                f"Product '{product['product_name']}' was archived (hidden from inventory) "
                "because it appears in past sales invoices."
            )

        cursor.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
        conn.commit()
        return True, f"Product '{product['product_name']}' deleted permanently."
    except Error as e:
        if conn:
            conn.rollback()
        return False, f"Database error: {e}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

# ----------------------------------------------------------------------------
# Low-Stock Alerts & Stock Movement Audit Queries (Phase 8)
# ----------------------------------------------------------------------------

def get_all_low_stock_products():
    """
    Fetch all active products whose available stock is less than or equal to
    their defined minimum stock level. Out-of-stock (0) items appear first.
    """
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
                p.purchase_price,
                p.selling_price,
                p.quantity_in_stock,
                p.min_stock_level,
                GREATEST(p.min_stock_level - p.quantity_in_stock, 0) AS shortfall
            FROM products p
            INNER JOIN categories c ON p.category_id = c.category_id
            WHERE p.is_active = 1 AND p.quantity_in_stock <= p.min_stock_level
            ORDER BY p.quantity_in_stock ASC, shortfall DESC, p.product_name ASC
            """
        )
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_recent_stock_movements(limit=25):
    """Fetch recent stock movement logs (INITIAL, RESTOCK, SALE, ADJUSTMENT)."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                sm.movement_id,
                p.product_name,
                p.sku,
                sm.movement_type,
                sm.quantity_change,
                sm.previous_quantity,
                sm.new_quantity,
                sm.reference_note,
                sm.created_at,
                COALESCE(u.full_name, 'System') AS actor_name
            FROM stock_movements sm
            INNER JOIN products p ON sm.product_id = p.product_id
            LEFT JOIN users u ON sm.user_id = u.user_id
            ORDER BY sm.created_at DESC, sm.movement_id DESC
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