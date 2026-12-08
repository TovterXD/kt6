from uuid import UUID

from sqlalchemy.exc import OperationalError

from app.celery_app import celery
from app.db import SessionLocal
from app.notifications.service import deliver_pending


@celery.task(autoretry_for=(OperationalError,), retry_backoff=True, max_retries=5, acks_late=True)
def deliver_ticket_notification(notification_id: str) -> int:
    with SessionLocal() as db:
        return deliver_pending(db, UUID(notification_id))


@celery.task(acks_late=True)
def recover_pending_notifications() -> int:
    with SessionLocal() as db:
        return deliver_pending(db)
