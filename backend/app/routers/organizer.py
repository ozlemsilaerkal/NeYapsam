"""Organizatörün kendi etkinliklerini yönettiği uç noktalar.

Kurallar:
  - Yeni etkinlik 'pending' (onay bekliyor) başlar; admin onaylayana kadar kimse görmez.
  - Onaylanmış ya da reddedilmiş bir etkinliğin içeriği değişirse tekrar onaya düşer.
  - Bir organizatör başkasının etkinliğini göremez/değiştiremez (404: varlığı bile sızmaz).
  - Fotoğraf sadece yükleme ile eklenir; dışarıdan rastgele bir image_url verilemez.
  - Geçmiş tarihli etkinlik eklenemez; onay bekleyen etkinlik sayısı sınırlıdır (spam'e karşı).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlmodel import Session, col, func, select

from app.auth import CurrentOrganizer
from app.database import get_session
from app.images import delete_uploaded_image, save_event_image
from app.models import Event, EventCreate, EventOrganizerView, EventStatus, EventUpdate, User, utcnow
from app.routers.events import check_event_dates

router = APIRouter(prefix="/organizer/events", tags=["Organizatör"])

SessionDep = Annotated[Session, Depends(get_session)]

# Organizatörün doğrudan değiştiremeyeceği alanlar
_PROTECTED_FIELDS = {"image_url"}

# Bir organizatörün aynı anda onay bekleyen en fazla etkinlik sayısı
MAX_PENDING = 20


def _require_future(starts_at) -> None:
    if starts_at <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Etkinliğin başlangıç zamanı ileride olmalı",
        )


def _check_pending_limit(session: Session, organizer: User) -> None:
    pending = session.exec(
        select(func.count()).select_from(Event).where(
            Event.organizer_id == organizer.id, Event.status == EventStatus.pending
        )
    ).one()
    if pending >= MAX_PENDING:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Onay bekleyen {MAX_PENDING} etkinliğin var; onaylanmalarını bekle.",
        )


def _own_event(session: Session, organizer: User, event_id: int) -> Event:
    event = session.get(Event, event_id)
    if event is None or event.organizer_id != organizer.id:
        raise HTTPException(status_code=404, detail=f"Etkinlik bulunamadı (id={event_id})")
    return event


@router.get("", response_model=list[EventOrganizerView], summary="Etkinliklerim")
def my_events(organizer: CurrentOrganizer, session: SessionDep):
    statement = (
        select(Event)
        .where(Event.organizer_id == organizer.id)
        .order_by(col(Event.starts_at).desc())
    )
    return session.exec(statement).all()


@router.post(
    "",
    response_model=EventOrganizerView,
    status_code=status.HTTP_201_CREATED,
    summary="Etkinlik ekle (onaya gönderilir)",
)
def create_event(data: EventCreate, organizer: CurrentOrganizer, session: SessionDep):
    _require_future(data.starts_at)
    check_event_dates(Event(**data.model_dump()), {})
    _check_pending_limit(session, organizer)
    values = data.model_dump(exclude=_PROTECTED_FIELDS)
    event = Event(**values, organizer_id=organizer.id, status=EventStatus.pending)
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@router.patch("/{event_id}", response_model=EventOrganizerView, summary="Etkinliğimi güncelle")
def update_event(event_id: int, data: EventUpdate, organizer: CurrentOrganizer, session: SessionDep):
    event = _own_event(session, organizer, event_id)
    changes = data.model_dump(exclude_unset=True, exclude=_PROTECTED_FIELDS)
    check_event_dates(event, changes)
    if "starts_at" in changes:
        _require_future(changes["starts_at"])
    if changes:
        event.sqlmodel_update(changes)
        # İçerik değişti: admin tekrar baksın
        event.status = EventStatus.pending
        event.rejection_reason = None
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Etkinliğimi sil")
def delete_event(event_id: int, organizer: CurrentOrganizer, session: SessionDep):
    event = _own_event(session, organizer, event_id)
    delete_uploaded_image(event.image_url)
    session.delete(event)
    session.commit()


@router.post("/{event_id}/image", response_model=EventOrganizerView, summary="Etkinlik fotoğrafı yükle")
def upload_image(
    event_id: int,
    organizer: CurrentOrganizer,
    session: SessionDep,
    file: Annotated[UploadFile, File(description="JPEG, PNG ya da WebP; en fazla 5 MB")],
):
    event = _own_event(session, organizer, event_id)
    new_url = save_event_image(file.file)
    delete_uploaded_image(event.image_url)  # eski fotoğrafı diskte bırakma
    event.image_url = new_url
    # Yeni fotoğraf da yayına girmeden önce görülmeli
    event.status = EventStatus.pending
    event.rejection_reason = None
    session.add(event)
    session.commit()
    session.refresh(event)
    return event
