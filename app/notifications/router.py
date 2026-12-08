from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.auth.dependencies import CurrentUser
from app.db import DbSession
from app.notifications import service
from app.notifications.schemas import NotificationPage, NotificationResponse

router = APIRouter(prefix="/notifications", tags=["Уведомления"])


@router.get("", response_model=NotificationPage)
def list_mine(
    db: DbSession,
    user: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 12,
):
    return service.list_notifications(db, user.id, offset, limit)


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_read(notification_id: UUID, db: DbSession, user: CurrentUser):
    notification = service.mark_read(db, user.id, notification_id)
    if notification is None:
        raise HTTPException(404, "Уведомление не найдено.")
    return notification
