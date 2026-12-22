from flask import Blueprint, jsonify, render_template, request

from services import dynamodb_service as db

room_bp = Blueprint("rooms", __name__)


@room_bp.route("/")
def home():
    rooms = db.list_rooms()[:3]
    return render_template("index.html", featured_rooms=rooms, aws=db.aws_status())


@room_bp.route("/rooms")
def rooms():
    check_in = request.args.get("check_in")
    check_out = request.args.get("check_out")
    guests = request.args.get("guests") or "1"
    error = None
    rooms_list = db.list_rooms()
    searched = bool(check_in and check_out)
    if searched:
        try:
            rooms_list, check_in, check_out = db.search_rooms(check_in, check_out, guests)
        except ValueError as exc:
            error = str(exc)
            rooms_list = []
    return render_template(
        "rooms.html",
        rooms=rooms_list,
        check_in=check_in or "",
        check_out=check_out or "",
        guests=guests,
        searched=searched,
        error=error,
    )


@room_bp.route("/api/rooms")
def api_rooms():
    check_in = request.args.get("check_in")
    check_out = request.args.get("check_out")
    guests = request.args.get("guests") or "1"
    if check_in and check_out:
        try:
            rooms_list, check_in, check_out = db.search_rooms(check_in, check_out, guests)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({"ok": True, "rooms": rooms_list, "check_in": check_in, "check_out": check_out})
    return jsonify({"ok": True, "rooms": db.list_rooms()})


@room_bp.route("/api/rooms/<room_id>")
def api_room(room_id):
    room = db.get_room(room_id)
    if not room:
        return jsonify({"ok": False, "error": "Room not found."}), 404
    return jsonify({"ok": True, "room": room})
