"""Data access for users, rooms, and bookings.

STORAGE_BACKEND=local  -> JSON files in /data (default, no AWS needed)
STORAGE_BACKEND=dynamodb -> Amazon DynamoDB via boto3 IAM credentials
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from flask import current_app, g

from services.local_store import LocalStore
from services.seed import SAMPLE_ROOMS, hashed_users

logger = logging.getLogger("blissful.db")


class StorageError(RuntimeError):
    pass


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def get_store():
    if "store" not in g:
        g.store = LocalStore(current_app.config["DATA_DIR"])
    return g.store


def backend():
    return current_app.config.get("STORAGE_BACKEND", "local")


def is_dynamodb():
    return backend() == "dynamodb"


def _ddb():
    import boto3
    from boto3.dynamodb.conditions import Attr, Key

    resource = boto3.resource("dynamodb", region_name=current_app.config["AWS_REGION"])
    return resource, Key, Attr


def _tables():
    resource, Key, Attr = _ddb()
    cfg = current_app.config
    return {
        "users": resource.Table(cfg["DDB_USERS_TABLE"]),
        "rooms": resource.Table(cfg["DDB_ROOMS_TABLE"]),
        "bookings": resource.Table(cfg["DDB_BOOKINGS_TABLE"]),
        "occupancy": resource.Table(cfg["DDB_OCCUPANCY_TABLE"]),
        "Key": Key,
        "Attr": Attr,
        "resource": resource,
    }


def _from_ddb(item):
    if item is None:
        return None
    converted = {}
    for key, value in item.items():
        if isinstance(value, Decimal):
            converted[key] = int(value) if value % 1 == 0 else float(value)
        elif isinstance(value, list):
            converted[key] = [_from_ddb(v) if isinstance(v, dict) else v for v in value]
        elif isinstance(value, dict):
            converted[key] = _from_ddb(value)
        else:
            converted[key] = value
    return converted


def nights_between(check_in, check_out):
    start = date.fromisoformat(check_in)
    end = date.fromisoformat(check_out)
    nights = []
    current = start
    while current < end:
        nights.append(current.isoformat())
        current += timedelta(days=1)
    return nights


def validate_dates(check_in, check_out):
    try:
        start = date.fromisoformat(check_in)
        end = date.fromisoformat(check_out)
    except (TypeError, ValueError) as exc:
        raise ValueError("Please choose valid check-in and check-out dates.") from exc
    if end <= start:
        raise ValueError("Check-out must be after check-in.")
    if start < date.today():
        raise ValueError("Check-in cannot be in the past.")
    if (end - start).days > 30:
        raise ValueError("Stays longer than 30 nights must be arranged with the hotel directly.")
    return start.isoformat(), end.isoformat()


def init_storage():
    """Prepare local seed data, or verify DynamoDB tables exist."""
    if not is_dynamodb():
        store = LocalStore(current_app.config["DATA_DIR"])
        store.seed_if_empty(hashed_users(), SAMPLE_ROOMS)
        logger.info("Local storage ready at %s", store.path)
        return {"backend": "local", "path": str(store.path)}

    try:
        tables = _tables()
        for name in ("users", "rooms", "bookings", "occupancy"):
            tables[name].table_status
        logger.info("DynamoDB tables reachable in %s", current_app.config["AWS_REGION"])
        _seed_dynamodb_if_empty(tables)
        return {"backend": "dynamodb", "region": current_app.config["AWS_REGION"]}
    except Exception as exc:
        raise StorageError(
            "STORAGE_BACKEND is dynamodb, but the tables could not be reached. "
            "Confirm the IAM role, region, and table names. Original error: "
            f"{exc}"
        ) from exc


def _seed_dynamodb_if_empty(tables):
    users = tables["users"].scan(Limit=1).get("Items", [])
    rooms = tables["rooms"].scan(Limit=1).get("Items", [])
    if not users:
        for user in hashed_users():
            tables["users"].put_item(Item=user)
    if not rooms:
        for room in SAMPLE_ROOMS:
            item = dict(room)
            item["price"] = Decimal(str(room["price"]))
            tables["rooms"].put_item(Item=item)


def get_user_by_email(email):
    email = (email or "").strip().lower()
    if not is_dynamodb():
        return get_store().get_user_by_email(email)
    tables = _tables()
    response = tables["users"].query(
        IndexName="email-index",
        KeyConditionExpression=tables["Key"]("email").eq(email),
    )
    items = response.get("Items") or []
    return _from_ddb(items[0]) if items else None


def get_user_by_id(user_id):
    if not is_dynamodb():
        return get_store().get_user_by_id(user_id)
    item = _tables()["users"].get_item(Key={"user_id": user_id}).get("Item")
    return _from_ddb(item)


def create_user(name, email, phone, password, role="guest"):
    email = email.strip().lower()
    if get_user_by_email(email):
        raise ValueError("An account with this email already exists.")
    from services.auth_service import hash_password

    user = {
        "user_id": new_id("usr"),
        "name": name.strip(),
        "email": email,
        "phone": phone.strip(),
        "role": role,
        "password_hash": hash_password(password),
        "created_at": utc_now(),
    }
    if not is_dynamodb():
        return get_store().create_user(user)
    _tables()["users"].put_item(
        Item=user,
        ConditionExpression="attribute_not_exists(user_id)",
    )
    return user


def list_users():
    if not is_dynamodb():
        return get_store().list_users()
    items = _scan_all(_tables()["users"])
    users = [_from_ddb(item) for item in items]
    for user in users:
        user.pop("password_hash", None)
    return users


def update_user(user_id, **updates):
    updates = {k: v for k, v in updates.items() if v is not None}
    if not is_dynamodb():
        return get_store().update_user(user_id, updates)
    table = _tables()["users"]
    expr_names = {}
    expr_values = {}
    parts = []
    for index, (key, value) in enumerate(updates.items()):
        expr_names[f"#k{index}"] = key
        expr_values[f":v{index}"] = value
        parts.append(f"#k{index} = :v{index}")
    table.update_item(
        Key={"user_id": user_id},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=expr_names,
        ExpressionAttributeValues=expr_values,
    )
    return get_user_by_id(user_id)


def list_rooms(include_inactive=False):
    if not is_dynamodb():
        return get_store().list_rooms(include_inactive=include_inactive)
    rooms = [_from_ddb(item) for item in _scan_all(_tables()["rooms"])]
    if not include_inactive:
        rooms = [r for r in rooms if r.get("is_active", True)]
    return sorted(rooms, key=lambda r: r.get("sort_order", 99))


def get_room(room_id):
    if not is_dynamodb():
        return get_store().get_room(room_id)
    item = _tables()["rooms"].get_item(Key={"room_id": room_id}).get("Item")
    return _from_ddb(item)


def upsert_room(room):
    if not room.get("room_id"):
        room["room_id"] = new_id("rm")
    room["price"] = float(room["price"])
    room["capacity"] = int(room["capacity"])
    room["is_active"] = bool(room.get("is_active", True))
    if not is_dynamodb():
        return get_store().upsert_room(room)
    item = dict(room)
    item["price"] = Decimal(str(room["price"]))
    _tables()["rooms"].put_item(Item=item)
    return room


def is_room_available(room_id, check_in, check_out, ignore_booking_id=None):
    check_in, check_out = validate_dates(check_in, check_out)
    if not is_dynamodb():
        return get_store().is_room_available(room_id, check_in, check_out, ignore_booking_id)
    tables = _tables()
    nights = nights_between(check_in, check_out)
    for night in nights:
        item = tables["occupancy"].get_item(Key={"room_id": room_id, "night": night}).get("Item")
        if item and item.get("booking_id") != ignore_booking_id:
            return False
    return True


def search_rooms(check_in, check_out, guests=1):
    check_in, check_out = validate_dates(check_in, check_out)
    guests = int(guests or 1)
    rooms = []
    for room in list_rooms():
        if room.get("capacity", 1) < guests:
            continue
        if is_room_available(room["room_id"], check_in, check_out):
            rooms.append(room)
    return rooms, check_in, check_out


def create_booking(user, room, check_in, check_out, guests, notes=""):
    check_in, check_out = validate_dates(check_in, check_out)
    guests = int(guests)
    if guests < 1:
        raise ValueError("At least one guest is required.")
    if guests > int(room.get("capacity", 1)):
        raise ValueError("This room cannot accommodate that many guests.")
    nights = nights_between(check_in, check_out)
    amount = round(float(room["price"]) * len(nights), 2)
    booking = {
        "booking_id": new_id("bkg"),
        "user_id": user["user_id"],
        "guest_name": user.get("name"),
        "guest_email": user.get("email"),
        "guest_phone": user.get("phone", ""),
        "room_id": room["room_id"],
        "room_name": room.get("name"),
        "room_type": room.get("room_type"),
        "check_in": check_in,
        "check_out": check_out,
        "nights": len(nights),
        "guests": guests,
        "amount": amount,
        "status": "confirmed",
        "notes": notes or "",
        "created_at": utc_now(),
    }

    if not is_dynamodb():
        return get_store().create_booking(booking)

    client = _tables()["resource"].meta.client
    try:
        client.transact_write_items(TransactItems=_booking_transact_items(booking, nights, room))
    except Exception as exc:
        message = str(exc)
        if "ConditionalCheckFailed" in message or "TransactionCanceled" in message:
            raise ValueError("This room is not available for the selected dates.") from exc
        raise StorageError(f"Could not save the booking in DynamoDB: {exc}") from exc
    return booking


def _to_plain(booking):
    item = dict(booking)
    item["amount"] = Decimal(str(booking["amount"]))
    item["nights"] = int(booking["nights"])
    item["guests"] = int(booking["guests"])
    return item


def _booking_transact_items(booking, nights, room):
    from boto3.dynamodb.types import TypeSerializer

    serializer = TypeSerializer()

    def ser(data):
        return {key: serializer.serialize(value) for key, value in data.items()}

    items = [
        {
            "Put": {
                "TableName": current_app.config["DDB_BOOKINGS_TABLE"],
                "Item": ser(_to_plain(booking)),
                "ConditionExpression": "attribute_not_exists(booking_id)",
            }
        }
    ]
    for night in nights:
        items.append(
            {
                "Put": {
                    "TableName": current_app.config["DDB_OCCUPANCY_TABLE"],
                    "Item": ser(
                        {
                            "room_id": room["room_id"],
                            "night": night,
                            "booking_id": booking["booking_id"],
                        }
                    ),
                    "ConditionExpression": "attribute_not_exists(room_id)",
                }
            }
        )
    return items


def get_booking(booking_id):
    if not is_dynamodb():
        return get_store().get_booking(booking_id)
    item = _tables()["bookings"].get_item(Key={"booking_id": booking_id}).get("Item")
    return _from_ddb(item)


def list_bookings(user_id=None, room_id=None):
    if not is_dynamodb():
        return get_store().list_bookings(user_id=user_id, room_id=room_id)
    tables = _tables()
    if user_id:
        response = tables["bookings"].query(
            IndexName="user_id-index",
            KeyConditionExpression=tables["Key"]("user_id").eq(user_id),
        )
        items = response.get("Items") or []
    else:
        items = _scan_all(tables["bookings"])
    bookings = [_from_ddb(item) for item in items]
    if room_id:
        bookings = [b for b in bookings if b["room_id"] == room_id]
    return sorted(bookings, key=lambda b: b.get("created_at", ""), reverse=True)


def cancel_booking(booking, actor):
    if booking["status"] == "cancelled":
        raise ValueError("This booking is already cancelled.")
    if booking["status"] == "completed":
        raise ValueError("Completed stays cannot be cancelled.")
    if date.fromisoformat(booking["check_in"]) < date.today() and actor.get("role") == "guest":
        raise ValueError("Past reservations cannot be cancelled online.")
    updates = {"status": "cancelled", "cancelled_at": utc_now(), "cancelled_by": actor.get("user_id")}
    if not is_dynamodb():
        return get_store().update_booking(booking["booking_id"], updates, release_occupancy=True)

    tables = _tables()
    nights = nights_between(booking["check_in"], booking["check_out"])
    from boto3.dynamodb.types import TypeSerializer

    serializer = TypeSerializer()
    transact = [
        {
            "Update": {
                "TableName": current_app.config["DDB_BOOKINGS_TABLE"],
                "Key": {
                    "booking_id": serializer.serialize(booking["booking_id"]),
                },
                "UpdateExpression": "SET #s = :cancelled, cancelled_at = :ts, cancelled_by = :actor",
                "ConditionExpression": "#s <> :cancelled",
                "ExpressionAttributeNames": {"#s": "status"},
                "ExpressionAttributeValues": {
                    ":cancelled": serializer.serialize("cancelled"),
                    ":ts": serializer.serialize(updates["cancelled_at"]),
                    ":actor": serializer.serialize(actor.get("user_id")),
                },
            }
        }
    ]
    for night in nights:
        transact.append(
            {
                "Delete": {
                    "TableName": current_app.config["DDB_OCCUPANCY_TABLE"],
                    "Key": {
                        "room_id": serializer.serialize(booking["room_id"]),
                        "night": serializer.serialize(night),
                    },
                }
            }
        )
    try:
        tables["resource"].meta.client.transact_write_items(TransactItems=transact)
    except Exception as exc:
        raise StorageError(f"Could not cancel the booking in DynamoDB: {exc}") from exc
    booking.update(updates)
    return booking


def update_booking_status(booking_id, status, actor):
    allowed = {"confirmed", "checked_in", "completed", "cancelled"}
    if status not in allowed:
        raise ValueError("Unknown booking status.")
    booking = get_booking(booking_id)
    if not booking:
        raise ValueError("Booking not found.")
    if status == "cancelled":
        return cancel_booking(booking, actor)
    if not is_dynamodb():
        return get_store().update_booking(booking_id, {"status": status, "updated_at": utc_now()})
    table = _tables()["bookings"]
    table.update_item(
        Key={"booking_id": booking_id},
        UpdateExpression="SET #s = :status, updated_at = :ts",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":status": status, ":ts": utc_now()},
    )
    booking["status"] = status
    return booking


def stats():
    if not is_dynamodb():
        return get_store().stats()
    users = list_users()
    rooms = list_rooms(include_inactive=True)
    bookings = list_bookings()
    active_rooms = [r for r in rooms if r.get("is_active", True)]
    today = date.today().isoformat()
    occupied = 0
    tables = _tables()
    for room in active_rooms:
        item = tables["occupancy"].get_item(Key={"room_id": room["room_id"], "night": today}).get("Item")
        if item:
            occupied += 1
    occupancy_pct = round((occupied / len(active_rooms)) * 100) if active_rooms else 0
    return {
        "total_users": len(users),
        "guest_count": len([u for u in users if u.get("role") == "guest"]),
        "staff_count": len([u for u in users if u.get("role") == "staff"]),
        "admin_count": len([u for u in users if u.get("role") == "admin"]),
        "total_rooms": len(active_rooms),
        "total_bookings": len(bookings),
        "active_bookings": len([b for b in bookings if b["status"] in {"confirmed", "checked_in"}]),
        "cancelled_bookings": len([b for b in bookings if b["status"] == "cancelled"]),
        "occupancy_percent": occupancy_pct,
        "occupied_rooms_today": occupied,
    }


def _scan_all(table):
    items = []
    response = table.scan()
    items.extend(response.get("Items") or [])
    while response.get("LastEvaluatedKey"):
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items") or [])
    return items


def aws_status():
    status = {
        "storage_backend": backend(),
        "dynamodb_ready": False,
        "sns_enabled": bool(current_app.config.get("SNS_ENABLED")),
        "sns_topic_configured": bool(current_app.config.get("SNS_TOPIC_ARN")),
    }
    if is_dynamodb():
        try:
            _tables()["rooms"].table_status
            status["dynamodb_ready"] = True
        except Exception as exc:
            status["dynamodb_error"] = str(exc)
    return status
