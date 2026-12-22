"""Amazon SNS booking notifications.

When SNS is not configured, messages are logged locally. The application
never pretends a notification was delivered to AWS.
"""

from __future__ import annotations

import json
import logging

from flask import current_app

logger = logging.getLogger("blissful.sns")


def _client():
    import boto3

    return boto3.client("sns", region_name=current_app.config["AWS_REGION"])


def sns_status():
    enabled = current_app.config.get("SNS_ENABLED")
    topic = current_app.config.get("SNS_TOPIC_ARN") or ""
    if not enabled:
        return {"configured": False, "reason": "SNS_ENABLED is false"}
    if not topic:
        return {"configured": False, "reason": "SNS_TOPIC_ARN is empty"}
    return {"configured": True, "topic_arn": topic}


def publish_notification(subject, message, attributes=None):
    status = sns_status()
    payload = {
        "subject": subject,
        "message": message,
        "attributes": attributes or {},
    }
    if not status["configured"]:
        logger.info("SNS skipped (%s): %s", status["reason"], json.dumps(payload))
        return {
            "delivered": False,
            "channel": "local-log",
            "reason": status["reason"],
        }

    try:
        client = _client()
        response = client.publish(
            TopicArn=current_app.config["SNS_TOPIC_ARN"],
            Subject=subject[:100],
            Message=message,
        )
        return {
            "delivered": True,
            "channel": "sns",
            "message_id": response.get("MessageId"),
        }
    except Exception as exc:
        logger.exception("SNS publish failed")
        return {
            "delivered": False,
            "channel": "sns",
            "reason": str(exc),
        }


def booking_confirmed(booking, room, guest):
    subject = f"Blissful Abodes booking confirmed ({booking['booking_id']})"
    message = (
        f"Dear {guest.get('name', 'guest')},\n\n"
        f"Your reservation at Blissful Abodes is confirmed.\n\n"
        f"Booking ID: {booking['booking_id']}\n"
        f"Room: {room.get('name')} ({room.get('room_type')})\n"
        f"Check-in: {booking['check_in']}\n"
        f"Check-out: {booking['check_out']}\n"
        f"Guests: {booking.get('guests')}\n"
        f"Amount: ${booking['amount']:.2f}\n\n"
        f"We look forward to welcoming you.\n"
        f"Blissful Abodes"
    )
    return publish_notification(
        subject,
        message,
        {
            "event": "booking_confirmed",
            "booking_id": booking["booking_id"],
            "room_type": room.get("room_type", ""),
        },
    )


def booking_cancelled(booking, room, guest):
    subject = f"Blissful Abodes booking cancelled ({booking['booking_id']})"
    message = (
        f"Dear {guest.get('name', 'guest')},\n\n"
        f"Your reservation has been cancelled.\n\n"
        f"Booking ID: {booking['booking_id']}\n"
        f"Room: {room.get('name')} ({room.get('room_type')})\n"
        f"Dates: {booking['check_in']} to {booking['check_out']}\n\n"
        f"Blissful Abodes"
    )
    return publish_notification(
        subject,
        message,
        {
            "event": "booking_cancelled",
            "booking_id": booking["booking_id"],
            "room_type": room.get("room_type", ""),
        },
    )
