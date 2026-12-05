from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models.user import (
    verify_user_credentials,
    get_all_users,
    create_user,
    toggle_user_status,
)

auth_bp = Blueprint("auth", __name__)


def login_required(view_func):
    """Decorator that redirects unauthenticated users to the login page."""
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view_func(*args, **kwargs)
    return wrapped_view


def admin_required(view_func):
    """Decorator that restricts access to users with the 'admin' role."""
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Administrator permission is required for this page.", "danger")
            return redirect(url_for("dashboard.index"))
        return view_func(*args, **kwargs)
    return wrapped_view


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    # If already logged in, send straight to dashboard
    if "user_id" in session:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter both username and password.", "danger")
            return render_template("login.html", entered_username=username)

        is_valid, result = verify_user_credentials(username, password)
        if not is_valid:
            flash(result, "danger")
            return render_template("login.html", entered_username=username)

        # Store safe user info in Flask's encrypted session cookie
        session.clear()
        session["user_id"] = result["user_id"]
        session["username"] = result["username"]
        session["full_name"] = result["full_name"]
        session["role"] = result["role"]

        flash(f"Welcome back, {result['full_name']}!", "success")

        # Redirect safely to the originally requested internal page, if present
        next_page = request.args.get("next", "")
        if next_page.startswith("/") and not next_page.startswith("//"):
            return redirect(next_page)
        return redirect(url_for("dashboard.index"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/users", methods=["GET", "POST"])
@login_required
@admin_required
def users():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "staff")

        if not username or not full_name or not password:
            flash("Username, full name, and password are required.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
        elif role not in ("admin", "staff"):
            flash("Invalid role selected.", "danger")
        else:
            ok, msg = create_user(username, full_name, email, password, role)
            flash(msg, "success" if ok else "danger")
            if ok:
                return redirect(url_for("auth.users"))

    all_users = get_all_users()
    return render_template("users.html", users=all_users)


@auth_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@admin_required
def toggle_user(user_id):
    if user_id == session.get("user_id"):
        flash("You cannot deactivate your own currently logged-in account.", "warning")
        return redirect(url_for("auth.users"))

    if toggle_user_status(user_id):
        flash("User account status updated.", "success")
    else:
        flash("Could not update user status.", "danger")
    return redirect(url_for("auth.users"))