"""File-backed local repository used when STORAGE_BACKEND=local."""

from __future__ import annotations

import json
import threading
from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path


def _today():
    return date.today().isoformat()


class LocalStore:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / "store.json"
        self._lock = threading.RLock()
        self._data = {
            "users": [],
            "rooms": [],
            "bookings": [],
            "occupancy": [],
        }
        self._load()

    def _load(self):
        if self.path.exists():
            with self.path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            self._data.update(loaded)

    def _save(self):
        tmp = self.path.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as handle:
            json.dump(self._data, handle, indent=2)
        tmp.replace(self.path)

    def snapshot(self):
        with self._lock:
            return deepcopy(self._data)

    def get_user_by_id(self, user_id):
        with self._lock:
            return deepcopy(next((u for u in self._data["users"] if u["user_id"] == user_id), None))

    def get_user_by_email(self, email):
        email = (email or "").strip().lower()
        with self._lock:
            return deepcopy(next((u for u in self._data["users"] if u["email"] == email), None))

    def create_user(self, user):
        with self._lock:
            if any(u["email"] == user["email"] for u in self._data["users"]):
                raise ValueError("An account with this email already exists.")
            self._data["users"].append(user)
            self._save()
            return deepcopy(user)

    def list_users(self):
        with self._lock:
            users = deepcopy(self._data["users"])
        for user in users:
            user.pop("password_hash", None)
        return users

    def update_user(self, user_id, updates):
        with self._lock:
            for user in self._data["users"]:
                if user["user_id"] == user_id:
                    user.update(updates)
                    self._save()
                    copy = deepcopy(user)
                    copy.pop("password_hash", None)
                    return copy
        return None

    def list_rooms(self, include_inactive=False):
        with self._lock:
            rooms = deepcopy(self._data["rooms"])
        if not include_inactive:
            rooms = [r for r in rooms if r.get("is_active", True)]
        return sorted(rooms, key=lambda r: r.get("sort_order", 99))

    def get_room(self, room_id):
        with self._lock:
            return deepcopy(next((r for r in self._data["rooms"] if r["room_id"] == room_id), None))

    def upsert_room(self, room):
        with self._lock:
            for index, existing in enumerate(self._data["rooms"]):
                if existing["room_id"] == room["room_id"]:
                    self._data["rooms"][index] = {**existing, **room}
                    self._save()
                    return deepcopy(self._data["rooms"][index])
            self._data["rooms"].append(room)
            self._save()
            return deepcopy(room)

    def nights(self, check_in, check_out):
        start = date.fromisoformat(check_in)
        end = date.fromisoformat(check_out)
        current = start
        nights = []
        while current < end:
            nights.append(current.isoformat())
            current += timedelta(days=1)
        return nights

    def is_room_available(self, room_id, check_in, check_out, ignore_booking_id=None):
        nights = self.nights(check_in, check_out)
        with self._lock:
            taken = {
                item["night"]
                for item in self._data["occupancy"]
                if item["room_id"] == room_id
                and item.get("booking_id") != ignore_booking_id
            }
        return all(night not in taken for night in nights)

    def create_booking(self, booking):
        nights = self.nights(booking["check_in"], booking["check_out"])
        if not nights:
            raise ValueError("Check-out must be after check-in.")
        with self._lock:
            taken = {
                item["night"]
                for item in self._data["occupancy"]
                if item["room_id"] == booking["room_id"]
            }
            overlap = [night for night in nights if night in taken]
            if overlap:
                raise ValueError("This room is not available for the selected dates.")
            self._data["bookings"].append(booking)
            for night in nights:
                self._data["occupancy"].append(
                    {
                        "room_id": booking["room_id"],
                        "night": night,
                        "booking_id": booking["booking_id"],
                    }
                )
            self._save()
            return deepcopy(booking)

    def get_booking(self, booking_id):
        with self._lock:
            return deepcopy(
                next((b for b in self._data["bookings"] if b["booking_id"] == booking_id), None)
            )

    def list_bookings(self, user_id=None, room_id=None):
        with self._lock:
            bookings = deepcopy(self._data["bookings"])
        if user_id:
            bookings = [b for b in bookings if b["user_id"] == user_id]
        if room_id:
            bookings = [b for b in bookings if b["room_id"] == room_id]
        return sorted(bookings, key=lambda b: b["created_at"], reverse=True)

    def update_booking(self, booking_id, updates, release_occupancy=False):
        with self._lock:
            booking = next((b for b in self._data["bookings"] if b["booking_id"] == booking_id), None)
            if not booking:
                return None
            booking.update(updates)
            if release_occupancy:
                self._data["occupancy"] = [
                    item for item in self._data["occupancy"] if item["booking_id"] != booking_id
                ]
            self._save()
            return deepcopy(booking)

    def stats(self):
        with self._lock:
            users = self._data["users"]
            rooms = self._data["rooms"]
            bookings = self._data["bookings"]
        active_rooms = [r for r in rooms if r.get("is_active", True)]
        confirmed = [b for b in bookings if b["status"] in {"confirmed", "checked_in"}]
        today = _today()
        occupied_today = {
            item["room_id"]
            for item in self.snapshot()["occupancy"]
            if item["night"] == today
        }
        occupancy_pct = 0
        if active_rooms:
            occupancy_pct = round((len(occupied_today) / len(active_rooms)) * 100)
        return {
            "total_users": len(users),
            "guest_count": len([u for u in users if u.get("role") == "guest"]),
            "staff_count": len([u for u in users if u.get("role") == "staff"]),
            "admin_count": len([u for u in users if u.get("role") == "admin"]),
            "total_rooms": len(active_rooms),
            "total_bookings": len(bookings),
            "active_bookings": len(confirmed),
            "cancelled_bookings": len([b for b in bookings if b["status"] == "cancelled"]),
            "occupancy_percent": occupancy_pct,
            "occupied_rooms_today": len(occupied_today),
        }

    def seed_if_empty(self, users, rooms):
        with self._lock:
            if not self._data["users"]:
                self._data["users"] = users
            if not self._data["rooms"]:
                self._data["rooms"] = rooms
            self._save()
