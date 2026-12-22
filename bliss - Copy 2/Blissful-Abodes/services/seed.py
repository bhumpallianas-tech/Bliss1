from services.auth_service import hash_password


SAMPLE_USERS = [
    {
        "user_id": "usr-admin-001",
        "name": "Amelia Hart",
        "email": "admin@blissfulabodes.com",
        "phone": "+1-212-555-0100",
        "role": "admin",
        "password": "Admin@123",
    },
    {
        "user_id": "usr-staff-001",
        "name": "Noah Bennett",
        "email": "staff@blissfulabodes.com",
        "phone": "+1-212-555-0101",
        "role": "staff",
        "password": "Staff@123",
    },
    {
        "user_id": "usr-guest-001",
        "name": "Sofia Alvarez",
        "email": "guest@blissfulabodes.com",
        "phone": "+1-212-555-0102",
        "role": "guest",
        "password": "Guest@123",
    },
]


SAMPLE_ROOMS = [
    {
        "room_id": "rm-101",
        "name": "Garden Courtyard Suite",
        "room_type": "Deluxe Suite",
        "price": 289,
        "capacity": 2,
        "size_sqft": 480,
        "beds": "1 King",
        "description": "A sunlit suite overlooking the courtyard gardens, with a soaking tub, marble bath, and evening turndown service.",
        "amenities": ["King bed", "Garden view", "Rain shower", "Espresso bar", "Wi-Fi"],
        "image": "https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1600&q=80",
        "is_active": True,
        "sort_order": 1,
    },
    {
        "room_id": "rm-102",
        "name": "Harbor View King",
        "room_type": "Premium King",
        "price": 245,
        "capacity": 2,
        "size_sqft": 390,
        "beds": "1 King",
        "description": "Floor-to-ceiling windows facing the harbor, tailored linens, and a quiet sitting alcove for morning coffee.",
        "amenities": ["Harbor view", "Work desk", "Mini bar", "Smart TV", "Wi-Fi"],
        "image": "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1600&q=80",
        "is_active": True,
        "sort_order": 2,
    },
    {
        "room_id": "rm-201",
        "name": "Family Residence",
        "room_type": "Family Suite",
        "price": 365,
        "capacity": 4,
        "size_sqft": 720,
        "beds": "1 King + 2 Twins",
        "description": "Two connecting spaces with a living room, suitable for families who want space without leaving the hotel.",
        "amenities": ["Two rooms", "Sofa seating", "Kitchenette", "Crib on request", "Wi-Fi"],
        "image": "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1600&q=80",
        "is_active": True,
        "sort_order": 3,
    },
    {
        "room_id": "rm-202",
        "name": "Library Double",
        "room_type": "Classic Double",
        "price": 189,
        "capacity": 2,
        "size_sqft": 320,
        "beds": "1 Queen",
        "description": "Warm wood tones, a reading nook, and a calm interior courtyard outlook — our most approachable stay.",
        "amenities": ["Queen bed", "Reading chair", "Climate control", "Wi-Fi"],
        "image": "https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1600&q=80",
        "is_active": True,
        "sort_order": 4,
    },
    {
        "room_id": "rm-301",
        "name": "Penthouse Terrace",
        "room_type": "Penthouse",
        "price": 620,
        "capacity": 3,
        "size_sqft": 980,
        "beds": "1 King + sofa bed",
        "description": "A private terrace, dining table for four, and a deep soaking tub. Reserved for longer, quieter stays.",
        "amenities": ["Private terrace", "Dining table", "Butler pantry", "Spa bath", "Wi-Fi"],
        "image": "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1600&q=80",
        "is_active": True,
        "sort_order": 5,
    },
    {
        "room_id": "rm-302",
        "name": "Spa Retreat Room",
        "room_type": "Wellness Room",
        "price": 275,
        "capacity": 2,
        "size_sqft": 410,
        "beds": "1 King",
        "description": "Dimmed lighting, a steam shower, and complimentary spa amenities. Designed for rest after travel.",
        "amenities": ["Steam shower", "Yoga mat", "Blackout drapes", "Herbal tea", "Wi-Fi"],
        "image": "https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1600&q=80",
        "is_active": True,
        "sort_order": 6,
    },
]


def hashed_users():
    prepared = []
    for user in SAMPLE_USERS:
        item = {k: v for k, v in user.items() if k != "password"}
        item["password_hash"] = hash_password(user["password"])
        prepared.append(item)
    return prepared
