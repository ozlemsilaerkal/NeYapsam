"""Admin işlemleri (X-Admin-Key ya da admin hesabı):
  - organizatörlerin gönderdiği etkinlikleri onaylama/reddetme
  - yerlere kendi çektiğin fotoğrafı yükleme
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from app.database import get_session
from app.images import delete_uploaded_image, save_place_image
from app.models import Event, EventOrganizerView, EventStatus, Place, PlacePublic
from app.security import require_admin

router = APIRouter(prefix="/admin/events", tags=["Admin"], dependencies=[Depends(require_admin)])
places_router = APIRouter(prefix="/admin/places", tags=["Admin"], dependencies=[Depends(require_admin)])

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


# ---------- Yer fotoğrafları ----------


def _place(session: Session, place_id: int) -> Place:
    place = session.get(Place, place_id)
    if place is None:
        raise HTTPException(status_code=404, detail=f"Yer bulunamadı (id={place_id})")
    return place


@places_router.post("/{place_id}/image", response_model=PlacePublic, summary="Yere kendi fotoğrafını yükle")
def upload_place_image(
    place_id: int,
    session: SessionDep,
    file: Annotated[UploadFile, File(description="JPEG, PNG ya da WebP; en fazla 5 MB")],
):
    place = _place(session, place_id)
    new_url = save_place_image(file.file)
    delete_uploaded_image(place.image_url)  # önceki yüklememiz varsa sil (Wikimedia'ya dokunmaz)
    place.image_url = new_url
    place.image_attribution = None  # kendi fotoğrafın: lisans atfı gerekmez
    session.add(place)
    session.commit()
    session.refresh(place)
    return place


@places_router.delete("/{place_id}/image", status_code=status.HTTP_204_NO_CONTENT, summary="Yerin fotoğrafını kaldır")
def remove_place_image(place_id: int, session: SessionDep):
    place = _place(session, place_id)
    delete_uploaded_image(place.image_url)
    place.image_url = None
    place.image_attribution = None
    session.add(place)
    session.commit()
