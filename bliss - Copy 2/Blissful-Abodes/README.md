# Blissful Abodes

A beginner-friendly hotel booking web application. Guests register, search rooms by date, and reserve them. Staff manage availability and booking status. Administrators manage users, rooms, bookings, and occupancy.

The default mode stores data in local JSON files so you can run everything without an AWS account. Amazon DynamoDB and Amazon SNS are implemented and used only when you turn them on.

## What is included

- Flask pages and REST endpoints for auth, rooms, bookings, staff, and admin
- Password hashing (never stored in plain text)
- Flask sessions and guest / staff / admin roles
- Overlap protection so the same room cannot be double-booked
- Local mock repository (`data/store.json`)
- DynamoDB tables, occupancy transactions, IAM policy, and SNS publish code
- Gunicorn production entry point

This project does **not** process payments.

## Local setup

Python 3.10+ is recommended.

```powershell
cd Blissful-Abodes
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

On macOS or Linux:

```bash
cd Blissful-Abodes
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

`STORAGE_BACKEND=local` is the default. Sample rooms and accounts are created on first start.

### Sample accounts

| Role  | Email                        | Password  |
|-------|------------------------------|-----------|
| Guest | guest@blissfulabodes.com     | Guest@123 |
| Staff | staff@blissfulabodes.com     | Staff@123 |
| Admin | admin@blissfulabodes.com     | Admin@123 |

## Feature tests (local)

1. Home: hero, hotel introduction, date search, featured rooms, footer.
2. Register a new guest, then sign out and sign in again.
3. Search rooms with a future check-in and later check-out.
4. Book a room. Confirm the booking appears on **My Stay**.
5. Try the same room and dates again — booking should be rejected.
6. Cancel the booking from the guest dashboard. Dates become free again.
7. Sign in as staff: take a room offline, update a booking status.
8. Sign in as admin: change a user role, add a room, view occupancy stats.
9. Visit `/health`. With local storage it should report `"ok": true` and `"storage_backend": "local"`.

SNS is off by default. Confirmed and cancelled bookings still succeed; the app logs that a notification was **not** delivered to AWS.

## Configuration

See `.env.example`.

| Variable | Local default | Meaning |
|----------|---------------|---------|
| `STORAGE_BACKEND` | `local` | `local` or `dynamodb` |
| `SNS_ENABLED` | `false` | Set `true` only with a real topic ARN |
| `SNS_TOPIC_ARN` | empty | Required for real notifications |
| `SECRET_KEY` | change it | Session signing key |
| `AWS_REGION` | `us-east-1` | Region for DynamoDB and SNS |

Do not put access keys in `.env` on EC2. Attach an IAM role to the instance instead.

## DynamoDB design

| Table | Keys | Purpose |
|-------|------|---------|
| `BlissfulAbodesUsers` | PK `user_id`, GSI `email-index` | Accounts and roles |
| `BlissfulAbodesRooms` | PK `room_id` | Room catalog |
| `BlissfulAbodesBookings` | PK `booking_id`, GSI `user_id-index` | Reservations |
| `BlissfulAbodesOccupancy` | PK `room_id`, SK `night` | One item per occupied night |

A booking writes the reservation and every occupied night in a DynamoDB transaction. If any night already exists, the whole write fails and the guest is told the room is taken.

Create tables with `deploy/create-tables.sh` (AWS CLI required).

## Amazon SNS

1. Create topic `BlissfulAbodesBookings`.
2. Subscribe an email or SMS number and confirm the subscription.
3. Set `SNS_ENABLED=true` and `SNS_TOPIC_ARN` to the topic ARN.
4. Confirmed and cancelled bookings publish a message with booking ID, room type, and dates.

Until those values are set, notifications are written to the application log only. The UI states that SNS was not used.

## IAM (least privilege)

1. Create an IAM role for EC2 (`AmazonEC2` trust).
2. Attach a customer-managed policy based on `deploy/iam-policy.json`.
3. Replace `REGION` and `ACCOUNT_ID`.
4. Attach the role to the EC2 instance.
5. Do not hardcode `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY`.

The policy allows DynamoDB read/write on the four Blissful Abodes tables (and their indexes) and `sns:Publish` on the booking topic only.

## EC2 deployment

1. Launch Amazon Linux 2023 or Ubuntu in a public subnet.
2. Security group: inbound TCP 22 from your IP, TCP 80/443 from the internet. The app binds Gunicorn to localhost; Nginx (or similar) listens on 80.
3. Attach the IAM role above.
4. Install Python, nginx, and git. Copy the project to `/home/ubuntu/Blissful-Abodes`.
5. Create `.env` with `FLASK_ENV=production`, a long `SECRET_KEY`, `STORAGE_BACKEND=dynamodb`, region, table names, and SNS settings.
6. `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
7. Install the systemd unit from `deploy/blissful-abodes.service`.
8. Proxy with Nginx to `127.0.0.1:8000`.

Run without systemd for a smoke test:

```bash
gunicorn --workers 3 --bind 0.0.0.0:8000 app:app
```

Open the instance public IP only after the security group allows it.

If DynamoDB is selected but tables or IAM are wrong, the process **fails to start** with a clear error. It does not silently fall back to local files.

## Project layout

```
Blissful-Abodes/
  app.py
  config.py
  requirements.txt
  README.md
  .env.example
  templates/
  static/css/style.css
  static/js/main.js
  services/   dynamodb_service.py, local_store.py, sns_service.py, auth_service.py
  routes/     auth, rooms, bookings, admin
  deploy/     IAM policy, table script, systemd unit
```

## REST examples

```text
POST /api/auth/register
POST /api/auth/login
GET  /api/rooms
GET  /api/rooms?check_in=2026-12-24&check_out=2026-12-26&guests=2
POST /api/bookings
GET  /api/bookings
POST /bookings/<id>/cancel
GET  /health
```
