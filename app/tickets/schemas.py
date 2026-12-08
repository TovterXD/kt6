from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import TicketStatus


class TicketCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=4, max_length=120)
    description: str = Field(min_length=10, max_length=4000)


class TicketUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TicketStatus


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    title: str
    description: str
    status: TicketStatus
    created_at: datetime
    updated_at: datetime


class TicketCounts(BaseModel):
    open: int = 0
    in_progress: int = 0
    resolved: int = 0


class TicketPage(BaseModel):
    items: list[TicketResponse]
    total: int
    counts: TicketCounts
