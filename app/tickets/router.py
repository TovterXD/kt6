from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.auth.dependencies import AdminUser, CurrentUser
from app.db import DbSession
from app.models import TicketStatus
from app.tickets import service
from app.tickets.schemas import TicketCreate, TicketPage, TicketResponse, TicketUpdate

router = APIRouter(prefix="/tickets", tags=["Заявки"])
admin_router = APIRouter(prefix="/admin/tickets", tags=["Администрирование"])

Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=50)]
Search = Annotated[str, Query(max_length=100)]


@router.post("", response_model=TicketResponse, status_code=201)
def create(data: TicketCreate, db: DbSession, user: CurrentUser):
    return service.create_ticket(db, user.id, data)


@router.get("", response_model=TicketPage)
def list_mine(
    db: DbSession,
    user: CurrentUser,
    status: TicketStatus | None = None,
    q: Search = "",
    offset: Offset = 0,
    limit: Limit = 12,
):
    return service.list_tickets(db, owner_id=user.id, status=status, search=q.strip(), offset=offset, limit=limit)


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_mine(ticket_id: UUID, db: DbSession, user: CurrentUser):
    ticket = service.get_my_ticket(db, user.id, ticket_id)
    if ticket is None:
        raise HTTPException(404, "Заявка не найдена.")
    return ticket


@admin_router.get("", response_model=TicketPage)
def list_all(
    db: DbSession,
    admin: AdminUser,
    status: TicketStatus | None = None,
    q: Search = "",
    offset: Offset = 0,
    limit: Limit = 12,
):
    return service.list_tickets(db, owner_id=None, status=status, search=q.strip(), offset=offset, limit=limit)


@admin_router.patch("/{ticket_id}", response_model=TicketResponse)
def update(ticket_id: UUID, data: TicketUpdate, db: DbSession, admin: AdminUser):
    ticket = service.update_status(db, ticket_id, data.status)
    if ticket is None:
        raise HTTPException(404, "Заявка не найдена.")
    return ticket
