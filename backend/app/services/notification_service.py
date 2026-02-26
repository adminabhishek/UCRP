import smtplib
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import settings
from app.core.enums import NotificationChannel, NotificationStatus
from app.core.logging import get_logger

logger = get_logger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _complaint_submitted_email(
    citizen_name: str,
    ticket_number: str,
    category: str,
    city_name: str = "",
) -> tuple[str, str]:
    subject = f"[UCRP] Complaint Received - {ticket_number}"
    body = f"""Dear {citizen_name},

Your complaint has been received and is being processed.

Ticket Number : {ticket_number}
Category      : {category.replace('_', ' ').title()}
City          : {city_name}
Status        : Submitted

You will receive an update once your complaint is assigned to the relevant department.

Thank you for using the UCRP Grievance Portal.

- UCRP Platform
"""
    return subject, body


def _complaint_status_updated_email(
    citizen_name: str,
    ticket_number: str,
    new_status: str,
    note: Optional[str] = None,
) -> tuple[str, str]:
    subject = f"[UCRP] Update on Your Complaint - {ticket_number}"
    note_section = f"\nOfficer Note: {note}\n" if note else ""
    body = f"""Dear {citizen_name},

Your complaint status has been updated.

Ticket Number : {ticket_number}
New Status    : {new_status.replace('_', ' ').title()}
{note_section}
If your complaint has been marked RESOLVED and the issue persists,
please contact your department directly or resubmit a new complaint.

- UCRP Platform
"""
    return subject, body


def _officer_new_complaint_email(
    officer_name: str,
    ticket_number: str,
    category: str,
    priority: str,
) -> tuple[str, str]:
    subject = f"[UCRP] New {priority.upper()} Priority Complaint - {ticket_number}"
    body = f"""Dear {officer_name},

A new complaint has been assigned to your department.

Ticket Number : {ticket_number}
Category      : {category.replace('_', ' ').title()}
Priority      : {priority.upper()}

Please log in to the UCRP Dashboard to review and take action.

- UCRP Platform
"""
    return subject, body


class NotificationService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def _log_notification(
        self,
        user_id: str,
        complaint_id: Optional[str],
        subject: str,
        body: str,
        status: NotificationStatus,
        error: Optional[str] = None,
    ) -> None:
        doc = {
            "_id": ObjectId(),
            "user_id": ObjectId(user_id),
            "complaint_id": ObjectId(complaint_id) if complaint_id else None,
            "channel": NotificationChannel.EMAIL.value,
            "subject": subject,
            "body": body,
            "status": status.value,
            "sent_at": _utcnow() if status == NotificationStatus.SENT else None,
            "error_message": error,
            "created_at": _utcnow(),
        }
        await self.db.notifications.insert_one(doc)

    async def _send_email(self, to_email: str, subject: str, body: str) -> bool:
        if not settings.MAIL_USERNAME or not settings.MAIL_SERVER:
            logger.info("Email skipped (not configured)", extra={"to_email": to_email, "subject": subject})
            return False

        try:
            msg = MIMEMultipart()
            msg["From"] = settings.MAIL_FROM
            msg["To"] = to_email
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain", "utf-8"))

            with smtplib.SMTP(settings.MAIL_SERVER, settings.MAIL_PORT) as server:
                if settings.MAIL_STARTTLS:
                    server.starttls()
                server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
                server.sendmail(settings.MAIL_FROM, to_email, msg.as_string())

            return True
        except Exception:
            logger.exception("SMTP send failed", extra={"to_email": to_email, "subject": subject})
            return False

    async def notify_complaint_submitted(
        self,
        user_id: str,
        user_email: str,
        user_name: str,
        complaint_id: str,
        ticket_number: str,
        category: str,
        city_name: str = "",
    ) -> None:
        subject, body = _complaint_submitted_email(user_name, ticket_number, category, city_name)
        success = await self._send_email(user_email, subject, body)
        await self._log_notification(
            user_id=user_id,
            complaint_id=complaint_id,
            subject=subject,
            body=body,
            status=NotificationStatus.SENT if success else NotificationStatus.FAILED,
            error=None if success else "SMTP send failed",
        )

    async def notify_status_updated(
        self,
        user_id: str,
        user_email: str,
        user_name: str,
        complaint_id: str,
        ticket_number: str,
        new_status: str,
        note: Optional[str] = None,
    ) -> None:
        subject, body = _complaint_status_updated_email(user_name, ticket_number, new_status, note)
        success = await self._send_email(user_email, subject, body)
        await self._log_notification(
            user_id=user_id,
            complaint_id=complaint_id,
            subject=subject,
            body=body,
            status=NotificationStatus.SENT if success else NotificationStatus.FAILED,
            error=None if success else "SMTP send failed",
        )

    async def notify_officer_new_complaint(
        self,
        officer_id: str,
        officer_email: str,
        officer_name: str,
        complaint_id: str,
        ticket_number: str,
        category: str,
        priority: str,
    ) -> None:
        subject, body = _officer_new_complaint_email(officer_name, ticket_number, category, priority)
        success = await self._send_email(officer_email, subject, body)
        await self._log_notification(
            user_id=officer_id,
            complaint_id=complaint_id,
            subject=subject,
            body=body,
            status=NotificationStatus.SENT if success else NotificationStatus.FAILED,
            error=None if success else "SMTP send failed",
        )
