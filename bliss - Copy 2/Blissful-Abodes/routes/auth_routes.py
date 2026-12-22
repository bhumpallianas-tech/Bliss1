import re

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from services import dynamodb_service as db
from services.auth_service import (
    current_user,
    login_required,
    login_user,
    logout_user,
    verify_password,
)

auth_bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _wants_json():
    return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json"


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("auth.dashboard_redirect"))
    if request.method == "POST":
        payload = request.get_json(silent=True) or request.form
        name = (payload.get("name") or "").strip()
        email = (payload.get("email") or "").strip().lower()
        phone = (payload.get("phone") or "").strip()
        password = payload.get("password") or ""
        confirm = payload.get("confirm_password") or password
        error = None
        if len(name) < 2:
            error = "Please enter your full name."
        elif not EMAIL_RE.match(email):
            error = "Please enter a valid email address."
        elif len(phone) < 7:
            error = "Please enter a valid phone number."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        elif password != confirm:
            error = "Passwords do not match."
        if error:
            if _wants_json():
                return jsonify({"ok": False, "error": error}), 400
            flash(error, "danger")
            return render_template("register.html")
        try:
            user = db.create_user(name, email, phone, password, role="guest")
        except ValueError as exc:
            if _wants_json():
                return jsonify({"ok": False, "error": str(exc)}), 400
            flash(str(exc), "danger")
            return render_template("register.html")
        login_user(user)
        if _wants_json():
            return jsonify({"ok": True, "redirect": url_for("auth.customer_dashboard")})
        flash("Welcome to Blissful Abodes. Your account is ready.", "success")
        return redirect(url_for("auth.customer_dashboard"))
    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user() and request.method == "GET":
        return redirect(url_for("auth.dashboard_redirect"))
    if request.method == "POST":
        payload = request.get_json(silent=True) or request.form
        email = (payload.get("email") or "").strip().lower()
        password = payload.get("password") or ""
        user = db.get_user_by_email(email)
        if not user or not verify_password(user.get("password_hash", ""), password):
            error = "Invalid email or password."
            if _wants_json():
                return jsonify({"ok": False, "error": error}), 401
            flash(error, "danger")
            return render_template("login.html")
        login_user(user)
        if _wants_json():
            return jsonify({"ok": True, "redirect": url_for("auth.dashboard_redirect")})
        flash(f"Signed in as {user['name']}.", "success")
        next_url = request.args.get("next") or url_for("auth.dashboard_redirect")
        return redirect(next_url)
    return render_template("login.html")


@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/dashboard")
@login_required
def dashboard_redirect():
    role = current_user()["role"]
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    if role == "staff":
        return redirect(url_for("admin.staff_dashboard"))
    return redirect(url_for("auth.customer_dashboard"))


@auth_bp.route("/account")
@login_required
def customer_dashboard():
    user = db.get_user_by_id(current_user()["user_id"])
    bookings = db.list_bookings(user_id=user["user_id"])
    current = [b for b in bookings if b["status"] in {"confirmed", "checked_in"}]
    history = [b for b in bookings if b["status"] not in {"confirmed", "checked_in"}]
    return render_template(
        "customer_dashboard.html",
        profile=user,
        current_bookings=current,
        history=history,
    )


@auth_bp.route("/api/auth/register", methods=["POST"])
def api_register():
    return register()


@auth_bp.route("/api/auth/login", methods=["POST"])
def api_login():
    return login()
