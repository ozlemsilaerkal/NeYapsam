from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, col, select

from app.database import get_session
from app.images import delete_uploaded_image
from app.models import Event, EventCategory, EventCreate, EventPublic, EventStatus, EventUpdate, utcnow
from app.queries import event_is_public, event_not_finished
from app.security import require_admin

router = APIRouter(prefix="/events", tags=["Etkinlikler"])

SessionDep = Annotated[Session, Depends(get_session)]


def _not_found(event_id: int) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Etkinlik bulunamadı (id={event_id})")


def check_event_dates(event: Event, changes: dict) -> None:
    """Sadece biri değişse bile tarih sırası bozulmasın: yeni değerleri eskilerle birleştirip kontrol et."""
    starts_at = changes.get("starts_at", event.starts_at)
    ends_at = changes.get("ends_at", event.ends_at)
    if ends_at is not None and ends_at <= starts_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bitiş zamanı (ends_at) başlangıçtan (starts_at) sonra olmalı",
        )


@router.get("", response_model=list[EventPublic], summary="Yaklaşan etkinlikleri listele")
def list_events(
    session: SessionDep,
    category: EventCategory | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    statement = select(Event).where(event_is_public(), event_not_finished(utcnow()))
    if category is not None:
        statement = statement.where(Event.category == category)
    statement = statement.order_by(col(Event.starts_at)).offset(offset).limit(limit)
    return session.exec(statement).all()


@router.get("/{event_id}", response_model=EventPublic, summary="Etkinlik detayı")
def get_event(event_id: int, session: SessionDep):
    event = session.get(Event, event_id)
    # Onaylanmamış etkinlik "yok" gibi davranır: varlığı bile sızmasın
    if event is None or event.status != EventStatus.approved:
        raise _not_found(event_id)
    return event


# ---------- Admin (X-Admin-Key) ----------


def _admin_get(session: Session, event_id: int) -> Event:
    event = session.get(Event, event_id)
    if event is None:
        raise _not_found(event_id)
    return event


@router.post(
    "",
    response_model=EventPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
    summary="Etkinlik ekle (admin, doğrudan yayında)",
)
def create_event(data: EventCreate, session: SessionDep):
    event = Event.model_validate(data)  # admin eklediği için status varsayılan olarak 'approved'
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@router.patch(
    "/{event_id}",
    response_model=EventPublic,
    dependencies=[Depends(require_admin)],
    summary="Etkinliği güncelle (admin)",
)
def update_event(event_id: int, data: EventUpdate, session: SessionDep):
    event = _admin_get(session, event_id)
    changes = data.model_dump(exclude_unset=True)
    check_event_dates(event, changes)
    event.sqlmodel_update(changes)
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
    summary="Etkinliği sil (admin)",
)
def delete_event(event_id: int, session: SessionDep):
    event = _admin_get(session, event_id)
    delete_uploaded_image(event.image_url)
    session.delete(event)
    session.commit()
