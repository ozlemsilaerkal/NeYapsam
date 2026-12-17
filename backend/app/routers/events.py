from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, and_, col, or_, select

from app.database import get_session
from app.models import Event, EventCategory, EventCreate, EventPublic, EventUpdate, utcnow
from app.security import require_admin

router = APIRouter(prefix="/events", tags=["Etkinlikler"])

SessionDep = Annotated[Session, Depends(get_session)]


def _get_or_404(session: Session, event_id: int) -> Event:
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail=f"Etkinlik bulunamadı (id={event_id})")
    return event


@router.get("", response_model=list[EventPublic], summary="Yaklaşan etkinlikleri listele")
def list_events(
    session: SessionDep,
    category: EventCategory | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    now = utcnow()
    # "Gelecek" = henüz bitmemiş: bitişi ileride olanlar (şu an devam edenler dahil)
    # ya da bitişi belli değilse başlangıcı ileride olanlar
    not_finished = or_(
        col(Event.ends_at) >= now,
        and_(col(Event.ends_at).is_(None), col(Event.starts_at) >= now),
    )
    statement = select(Event).where(not_finished)
    if category is not None:
        statement = statement.where(Event.category == category)
    statement = statement.order_by(col(Event.starts_at)).offset(offset).limit(limit)
    return session.exec(statement).all()


@router.get("/{event_id}", response_model=EventPublic, summary="Etkinlik detayı")
def get_event(event_id: int, session: SessionDep):
    return _get_or_404(session, event_id)


@router.post(
    "",
    response_model=EventPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
    summary="Etkinlik ekle (admin)",
)
def create_event(data: EventCreate, session: SessionDep):
    event = Event.model_validate(data)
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
    event = _get_or_404(session, event_id)
    changes = data.model_dump(exclude_unset=True)

    # Sadece biri değişse bile tarih sırası bozulmasın diye yeni değerleri eskilerle birleştirip kontrol et
    starts_at = changes.get("starts_at", event.starts_at)
    ends_at = changes.get("ends_at", event.ends_at)
    if ends_at is not None and ends_at <= starts_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bitiş zamanı (ends_at) başlangıçtan (starts_at) sonra olmalı",
        )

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
    event = _get_or_404(session, event_id)
    session.delete(event)
    session.commit()
