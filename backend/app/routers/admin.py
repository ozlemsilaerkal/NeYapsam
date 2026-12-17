"""Admin moderasyonu: organizatörlerin gönderdiği etkinlikleri onaylama/reddetme (X-Admin-Key)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from app.database import get_session
from app.models import Event, EventOrganizerView, EventStatus
from app.security import require_admin

router = APIRouter(prefix="/admin/events", tags=["Admin"], dependencies=[Depends(require_admin)])

SessionDep = Annotated[Session, Depends(get_session)]


class RejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500, description="Organizatöre gösterilecek neden")


def _get(session: Session, event_id: int) -> Event:
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail=f"Etkinlik bulunamadı (id={event_id})")
    return event


@router.get("", response_model=list[EventOrganizerView], summary="Duruma göre etkinlikler (varsayılan: onay bekleyenler)")
def list_by_status(session: SessionDep, status: EventStatus = EventStatus.pending):
    statement = select(Event).where(Event.status == status).order_by(col(Event.created_at))
    return session.exec(statement).all()


@router.post("/{event_id}/approve", response_model=EventOrganizerView, summary="Onayla (yayına al)")
def approve(event_id: int, session: SessionDep):
    event = _get(session, event_id)
    event.status = EventStatus.approved
    event.rejection_reason = None
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@router.post("/{event_id}/reject", response_model=EventOrganizerView, summary="Reddet (nedeniyle)")
def reject(event_id: int, data: RejectRequest, session: SessionDep):
    event = _get(session, event_id)
    event.status = EventStatus.rejected
    event.rejection_reason = data.reason
    session.add(event)
    session.commit()
    session.refresh(event)
    return event
