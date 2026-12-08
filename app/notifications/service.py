from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Notification, Ticket
from app.notifications.schemas import NotificationPage


def list_notifications(db: Session, owner_id: UUID, offset: int, limit: int) -> NotificationPage:
    base = select(Notification).join(Ticket).where(
        Ticket.owner_id == owner_id,
        Notification.delivered_at.is_not(None),
    )
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    unread = db.scalar(select(func.count()).select_from(base.where(Notification.read_at.is_(None)).subquery()))
    rows = db.scalars(
        base.order_by(Notification.delivered_at.desc(), Notification.id.desc()).offset(offset).limit(limit)
    ).all()
    return NotificationPage(items=rows, total=total, unread=unread)


def mark_read(db: Session, owner_id: UUID, notification_id: UUID) -> Notification | None:
    notification = db.scalar(
        select(Notification).join(Ticket).where(
            Ticket.owner_id == owner_id,
            Notification.id == notification_id,
            Notification.delivered_at.is_not(None),
        ).with_for_update(of=Notification)
    )
    if notification is not None:
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
        db.commit()
    return notification


def deliver_pending(db: Session, notification_id: UUID | None = None) -> int:
    pending = (
        select(Notification)
        .where(Notification.delivered_at.is_(None))
        .options(joinedload(Notification.ticket))
        .order_by(Notification.created_at, Notification.id)
        .with_for_update(of=Notification, skip_locked=True)
        .limit(100)
    )
    if notification_id is not None:
        pending = pending.where(Notification.id == notification_id)
    rows = db.scalars(pending).all()
    delivered_at = datetime.now(UTC)
    for notification in rows:
        notification.message = f"Заявка «{notification.ticket.title}» принята. Мы добавили её в очередь поддержки."
        notification.delivered_at = delivered_at
    db.commit()
    return len(rows)
