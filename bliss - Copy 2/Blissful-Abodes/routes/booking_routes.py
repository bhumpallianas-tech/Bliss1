from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from services import dynamodb_service as db
from services import sns_service
from services.auth_service import current_user, login_required

booking_bp = Blueprint("bookings", __name__)


def _json():
    return request.path.startswith("/api/") or request.is_json


@booking_bp.route("/book/<room_id>", methods=["GET", "POST"])
@login_required
def book(room_id):
    room = db.get_room(room_id)
    if not room or not room.get("is_active", True):
        flash("That room is not available.", "danger")
        return redirect(url_for("rooms.rooms"))

    user = db.get_user_by_id(current_user()["user_id"])
    check_in = request.values.get("check_in") or ""
    check_out = request.values.get("check_out") or ""
    guests = request.values.get("guests") or "1"
    notes = request.values.get("notes") or ""

    if request.method == "POST":
        try:
            check_in, check_out = db.validate_dates(check_in, check_out)
            guests_n = int(guests)
            nights = db.nights_between(check_in, check_out)
            booking = db.create_booking(user, room, check_in, check_out, guests_n, notes)
            notice = sns_service.booking_confirmed(booking, room, user)
            booking["notification"] = notice
            if _json():
                return jsonify({"ok": True, "booking": booking, "notification": notice})
            if notice.get("delivered"):
                flash(
                    f"Booking {booking['booking_id']} is confirmed. A notification was sent via Amazon SNS.",
                    "success",
                )
            else:
                flash(
                    f"Booking {booking['booking_id']} is confirmed. "
                    f"Email/SMS notification was not sent ({notice.get('reason')}). "
                    "Enable SNS in .env when AWS is configured.",
                    "success",
                )
            return redirect(url_for("auth.customer_dashboard"))
        except ValueError as exc:
            if _json():
                return jsonify({"ok": False, "error": str(exc)}), 400
            flash(str(exc), "danger")
        except db.StorageError as exc:
            if _json():
                return jsonify({"ok": False, "error": str(exc)}), 503
            flash(str(exc), "danger")

    nights = 0
    total = 0
    available = None
    date_error = None
    if check_in and check_out:
        try:
            check_in, check_out = db.validate_dates(check_in, check_out)
            nights = len(db.nights_between(check_in, check_out))
            total = round(float(room["price"]) * nights, 2)
            available = db.is_room_available(room_id, check_in, check_out)
        except ValueError as exc:
            date_error = str(exc)

    return render_template(
        "booking.html",
        room=room,
        profile=user,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        notes=notes,
        nights=nights,
        total=total,
        available=available,
        date_error=date_error,
    )


@booking_bp.route("/bookings/<booking_id>/cancel", methods=["POST"])
@login_required
def cancel(booking_id):
    actor = db.get_user_by_id(current_user()["user_id"])
    booking = db.get_booking(booking_id)
    if not booking:
        if _json():
            return jsonify({"ok": False, "error": "Booking not found."}), 404
        flash("Booking not found.", "danger")
        return redirect(url_for("auth.dashboard_redirect"))
    if actor["role"] == "guest" and booking["user_id"] != actor["user_id"]:
        flash("You can only cancel your own bookings.", "danger")
        return redirect(url_for("auth.customer_dashboard"))
    try:
        updated = db.cancel_booking(booking, actor)
        room = db.get_room(booking["room_id"]) or {"name": booking.get("room_name"), "room_type": booking.get("room_type")}
        guest = db.get_user_by_id(booking["user_id"]) or {"name": booking.get("guest_name")}
        notice = sns_service.booking_cancelled(updated, room, guest)
        if _json():
            return jsonify({"ok": True, "booking": updated, "notification": notice})
        flash(f"Booking {booking_id} has been cancelled.", "info")
    except ValueError as exc:
        if _json():
            return jsonify({"ok": False, "error": str(exc)}), 400
        flash(str(exc), "danger")
    return redirect(request.form.get("next") or url_for("auth.dashboard_redirect"))


@booking_bp.route("/api/bookings", methods=["GET", "POST"])
@login_required
def api_bookings():
    user = current_user()
    if request.method == "GET":
        if user["role"] in {"staff", "admin"}:
            return jsonify({"ok": True, "bookings": db.list_bookings()})
        return jsonify({"ok": True, "bookings": db.list_bookings(user_id=user["user_id"])})

    payload = request.get_json(silent=True) or request.form
    room = db.get_room(payload.get("room_id"))
    if not room:
        return jsonify({"ok": False, "error": "Room not found."}), 404
    guest = db.get_user_by_id(user["user_id"])
    try:
        booking = db.create_booking(
            guest,
            room,
            payload.get("check_in"),
            payload.get("check_out"),
            payload.get("guests") or 1,
            payload.get("notes") or "",
        )
        notice = sns_service.booking_confirmed(booking, room, guest)
        return jsonify({"ok": True, "booking": booking, "notification": notice})
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
