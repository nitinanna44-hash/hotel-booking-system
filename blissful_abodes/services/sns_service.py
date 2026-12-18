"""AWS SNS notification service with DynamoDB audit logging."""

from __future__ import annotations

import logging
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config import Config
from services.dynamodb_service import db_service

logger = logging.getLogger(__name__)


class SNSService:
    """Publishes booking, staff, and administrative alerts via AWS SNS."""

    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            # Uses EC2 IAM Role or standard AWS credential chain; never hardcoded keys
            self._client = boto3.client("sns", region_name=Config.AWS_REGION)
        return self._client

    def _publish(
        self,
        topic_arn: str,
        recipient_scope: str,
        subject: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        status = "Logged (Local Mode)"
        message_id = None

        if Config.SNS_ENABLED and topic_arn:
            try:
                response = self.client.publish(
                    TopicArn=topic_arn,
                    Subject=subject[:100],
                    Message=message,
                )
                message_id = response.get("MessageId")
                status = f"Sent via AWS SNS ({message_id})"
            except (ClientError, BotoCoreError) as exc:
                logger.warning("AWS SNS publish failed: %s", exc)
                status = f"SNS Fallback Logged ({exc.__class__.__name__})"

        return db_service.log_notification(
            recipient_scope=recipient_scope,
            subject=subject,
            message=message,
            channel="AWS SNS" if Config.SNS_ENABLED and topic_arn else "In-App & SNS Ready",
            status=status,
            metadata={**(metadata or {}), "sns_message_id": message_id},
        )

    def send_booking_confirmation(self, booking: dict[str, Any], user: dict[str, Any]) -> None:
        subject = f"Blissful Abodes Confirmation: {booking['booking_id']}"
        body = (
            f"Dear {booking['guest_name']},\n\n"
            f"Thank you for choosing {Config.APP_NAME} — {Config.TAGLINE}\n"
            f"Your reservation has been confirmed.\n\n"
            f"Booking ID: {booking['booking_id']}\n"
            f"Room: {booking['room_name']} ({booking['room_id']}) - {booking['room_category']}\n"
            f"Check-in: {booking['check_in']} (from 3:00 PM)\n"
            f"Check-out: {booking['check_out']} (until 12:00 PM)\n"
            f"Guests: {booking['guests']}\n"
            f"Total Paid: {Config.CURRENCY_SYMBOL}{booking['total_amount']:.2f}\n\n"
            f"We look forward to welcoming you.\n"
            f"Blissful Abodes Concierge | {Config.HOTEL_PHONE}"
        )
        self._publish(
            Config.SNS_GUEST_TOPIC_ARN,
            f"GUEST#{user['user_id']}",
            subject,
            body,
            {"booking_id": booking["booking_id"], "guest_email": booking["guest_email"]},
        )

    def notify_staff_new_reservation(self, booking: dict[str, Any]) -> None:
        subject = f"New Reservation Alert: {booking['booking_id']} ({booking['room_id']})"
        body = (
            f"Front Desk & Concierge Alert:\n"
            f"Booking ID: {booking['booking_id']}\n"
            f"Guest: {booking['guest_name']} ({booking['guest_email']})\n"
            f"Room: {booking['room_id']} - {booking['room_name']} [{booking['room_category']}]\n"
            f"Dates: {booking['check_in']} to {booking['check_out']} ({booking['nights']} nights)\n"
            f"Guests: {booking['guests']}\n"
            f"Special Requests: {booking.get('special_requests') or 'None'}"
        )
        self._publish(
            Config.SNS_STAFF_TOPIC_ARN,
            "STAFF",
            subject,
            body,
            {"booking_id": booking["booking_id"], "room_id": booking["room_id"]},
        )

    def send_booking_cancellation(
        self, booking: dict[str, Any], cancelled_by: str = "Guest"
    ) -> None:
        subject = f"Booking Cancelled: {booking['booking_id']}"
        body = (
            f"Reservation {booking['booking_id']} for {booking['guest_name']} "
            f"(Room {booking['room_id']} - {booking['room_name']}, "
            f"{booking['check_in']} to {booking['check_out']}) has been cancelled by {cancelled_by}.\n"
            f"Refundable Amount: {Config.CURRENCY_SYMBOL}{booking['total_amount']:.2f}"
        )
        self._publish(
            Config.SNS_GUEST_TOPIC_ARN,
            f"GUEST#{booking['user_id']}",
            subject,
            body,
            {"booking_id": booking["booking_id"], "cancelled_by": cancelled_by},
        )
        self._publish(
            Config.SNS_STAFF_TOPIC_ARN,
            "STAFF",
            f"Staff Cancellation Notice: {booking['booking_id']}",
            body,
            {"booking_id": booking["booking_id"], "cancelled_by": cancelled_by},
        )

    def send_admin_alert(self, subject: str, message: str, metadata: dict[str, Any] | None = None) -> None:
        self._publish(
            Config.SNS_ADMIN_TOPIC_ARN,
            "ADMIN",
            f"[Blissful Abodes Admin] {subject}",
            message,
            metadata,
        )


sns_service = SNSService()
