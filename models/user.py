from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection


def get_user_by_username(username):
    """Fetch a single user record by username, or None if not found."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT user_id, username, full_name, email, password_hash, role, is_active, created_at
            FROM users
            WHERE username = %s
            """,
            (username,),
        )
        return cursor.fetchone()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_user_by_id(user_id):
    """Fetch a user record by primary key user_id."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT user_id, username, full_name, email, role, is_active, created_at
            FROM users
            WHERE user_id = %s
            """,
            (user_id,),
        )
        return cursor.fetchone()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def verify_user_credentials(username, password):
    """
    Validate username and plain-text password against the hashed password in MySQL.
    Returns (True, user_dict) if valid, or (False, error_message) if invalid.
    """
    user = get_user_by_username(username)
    if not user:
        return False, "Invalid username or password."

    if not user["is_active"]:
        return False, "Your account has been deactivated. Contact the administrator."

    if not check_password_hash(user["password_hash"], password):
        return False, "Invalid username or password."

    return True, user


def get_all_users():
    """Return all users ordered by newest first (excludes password hashes)."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT user_id, username, full_name, email, role, is_active, created_at
            FROM users
            ORDER BY user_id ASC
            """
        )
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def create_user(username, full_name, email, password, role="staff"):
    """
    Create a new user with a securely hashed password.
    Returns (True, 'Success message') or (False, 'Error message').
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Check duplicate username or email
        cursor.execute(
            "SELECT user_id FROM users WHERE username = %s OR (email IS NOT NULL AND email = %s)",
            (username, email if email else None),
        )
        if cursor.fetchone():
            return False, "Username or email already exists."

        password_hash = generate_password_hash(password)
        cursor.execute(
            """
            INSERT INTO users (username, full_name, email, password_hash, role)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (username, full_name, email if email else None, password_hash, role),
        )
        conn.commit()
        return True, f"User '{username}' created successfully."
    except Error as e:
        if conn:
            conn.rollback()
        return False, f"Database error: {e}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def toggle_user_status(user_id):
    """Enable or disable a user account."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET is_active = NOT is_active WHERE user_id = %s",
            (user_id,),
        )
        conn.commit()
        return cursor.rowcount > 0
    except Error:
        if conn:
            conn.rollback()
        return False
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()