from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from services import dynamodb_service as db
from services.auth_service import roles_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/staff")
@roles_required("staff", "admin")
def staff_dashboard():
    bookings = db.list_bookings()
    rooms = db.list_rooms(include_inactive=True)
    return render_template(
        "staff_dashboard.html",
        bookings=bookings,
        rooms=rooms,
        stats=db.stats(),
    )


@admin_bp.route("/staff/bookings/<booking_id>/status", methods=["POST"])
@roles_required("staff", "admin")
def update_status(booking_id):
    status = (request.form.get("status") or "").strip()
    actor = {"user_id": session.get("user_id"), "role": session.get("role")}
    try:
        db.update_booking_status(booking_id, status, actor)
        flash("Booking status updated.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(request.form.get("next") or url_for("admin.staff_dashboard"))


@admin_bp.route("/staff/rooms/<room_id>/availability", methods=["POST"])
@roles_required("staff", "admin")
def toggle_room(room_id):
    room = db.get_room(room_id)
    if not room:
        flash("Room not found.", "danger")
        return redirect(url_for("admin.staff_dashboard"))
    room["is_active"] = request.form.get("is_active") == "1"
    db.upsert_room(room)
    state = "available for booking" if room["is_active"] else "taken offline"
    flash(f"{room['name']} is now {state}.", "success")
    dest = "admin.dashboard" if request.form.get("next") == "admin" else "admin.staff_dashboard"
    return redirect(url_for(dest))


@admin_bp.route("/admin")
@roles_required("admin")
def dashboard():
    return render_template(
        "admin_dashboard.html",
        stats=db.stats(),
        users=db.list_users(),
        rooms=db.list_rooms(include_inactive=True),
        bookings=db.list_bookings(),
        aws=db.aws_status(),
    )


@admin_bp.route("/admin/users/<user_id>/role", methods=["POST"])
@roles_required("admin")
def set_role(user_id):
    role = (request.form.get("role") or "").strip()
    if role not in {"guest", "staff", "admin"}:
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.dashboard"))
    db.update_user(user_id, role=role)
    flash("User role updated.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/admin/rooms", methods=["POST"])
@roles_required("admin")
def save_room():
    amenities = [item.strip() for item in (request.form.get("amenities") or "").split(",") if item.strip()]
    room = {
        "room_id": request.form.get("room_id") or None,
        "name": (request.form.get("name") or "").strip(),
        "room_type": (request.form.get("room_type") or "").strip(),
        "price": request.form.get("price") or 0,
        "capacity": request.form.get("capacity") or 1,
        "size_sqft": int(request.form.get("size_sqft") or 0),
        "beds": (request.form.get("beds") or "").strip(),
        "description": (request.form.get("description") or "").strip(),
        "amenities": amenities,
        "image": (request.form.get("image") or "").strip(),
        "is_active": request.form.get("is_active") == "1",
        "sort_order": int(request.form.get("sort_order") or 99),
    }
    if not room["name"] or not room["room_type"]:
        flash("Room name and type are required.", "danger")
        return redirect(url_for("admin.dashboard"))
    saved = db.upsert_room(room)
    flash(f"Saved {saved['name']}.", "success")
    return redirect(url_for("admin.dashboard"))
