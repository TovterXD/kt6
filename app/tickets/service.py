import logging
from uuid import UUID

from kombu.exceptions import OperationalError
from redis.exceptions import RedisError
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models import Notification, Ticket, TicketStatus
from app.notifications.tasks import deliver_ticket_notification
from app.tickets.schemas import TicketCounts, TicketCreate, TicketPage

logger = logging.getLogger(__name__)


def create_ticket(db: Session, owner_id: UUID, data: TicketCreate) -> Ticket:
    ticket = Ticket(owner_id=owner_id, title=data.title, description=data.description)
    notification = Notification(ticket=ticket)
    db.add(notification)
    db.commit()

    try:
        deliver_ticket_notification.apply_async(args=[str(notification.id)], retry=False)
    except (OperationalError, RedisError, OSError):
        logger.warning("Notification %s will be picked up by the periodic task", notification.id, exc_info=True)
    return ticket


def list_tickets(
    db: Session,
    *,
    owner_id: UUID | None,
    status: TicketStatus | None,
    search: str,
    offset: int,
    limit: int,
) -> TicketPage:
    base = select(Ticket)
    aggregate = select(Ticket.status, func.count()).group_by(Ticket.status)
    if owner_id is not None:
        owned_by_user = Ticket.owner_id == owner_id
        base = base.where(owned_by_user)
        aggregate = aggregate.where(owned_by_user)
    counts = TicketCounts(**dict(db.execute(aggregate).all()))
    if status is not None:
        base = base.where(Ticket.status == status)
    if search:
        base = base.where(or_(
            Ticket.title.icontains(search, autoescape=True),
            Ticket.description.icontains(search, autoescape=True),
        ))
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.scalars(base.order_by(Ticket.created_at.desc(), Ticket.id.desc()).offset(offset).limit(limit)).all()
    return TicketPage(items=rows, total=total, counts=counts)


def get_my_ticket(db: Session, owner_id: UUID, ticket_id: UUID) -> Ticket | None:
    return db.scalar(select(Ticket).where(Ticket.id == ticket_id, Ticket.owner_id == owner_id))


def update_status(db: Session, ticket_id: UUID, status: TicketStatus) -> Ticket | None:
    ticket = db.scalar(
        update(Ticket).where(Ticket.id == ticket_id)
        .values(status=status, updated_at=func.now())
        .returning(Ticket)
    )
    db.commit()
    return ticket
