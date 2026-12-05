import mysql.connector
from mysql.connector import Error
from config import Config


def get_db_connection():
    """
    Create and return a new connection to the MySQL 8 database.
    Caller is responsible for closing the connection.
    """
    try:
        connection = mysql.connector.connect(**Config.get_db_config())
        return connection
    except Error as e:
        print(f"[Database Error] Could not connect to MySQL: {e}")
        raise


def test_db_connection():
    """
    Verify database connectivity and return basic live statistics.
    Returns (True, stats_dict) on success, or (False, error_message) on failure.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT VERSION() AS mysql_version")
        version_row = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) AS count FROM categories")
        categories_count = cursor.fetchone()["count"]

        cursor.execute("SELECT COUNT(*) AS count FROM products")
        products_count = cursor.fetchone()["count"]

        cursor.execute("SELECT COUNT(*) AS count FROM customers")
        customers_count = cursor.fetchone()["count"]

        cursor.execute("SELECT COUNT(*) AS count FROM users")
        users_count = cursor.fetchone()["count"]

        return True, {
            "mysql_version": version_row["mysql_version"],
            "database_name": Config.DB_NAME,
            "categories": categories_count,
            "products": products_count,
            "customers": customers_count,
            "users": users_count,
        }
    except Error as e:
        return False, str(e)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()