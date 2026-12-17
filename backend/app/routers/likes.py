"""Giriş yapmış kullanıcının beğenileri (sunucuda saklanır, telefonlar arasında taşınır)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.auth import CurrentUser
from app.database import get_session
from app.models import Event, EventPublic, EventStatus, Like, LikeKind, Place, PlacePublic

router = APIRouter(prefix="/me/likes", tags=["Beğeniler"])

SessionDep = Annotated[Session, Depends(get_session)]


class LikedItem(BaseModel):
    kind: LikeKind
    liked_at: datetime
    place: PlacePublic | None = None
    event: EventPublic | None = None


def _item_exists(session: Session, kind: LikeKind, item_id: int) -> bool:
    if kind == LikeKind.place:
        return session.get(Place, item_id) is not None
    event = session.get(Event, item_id)
    return event is not None and event.status == EventStatus.approved


@router.get("", response_model=list[LikedItem], summary="Beğendiklerim (en yeni önce)")
def my_likes(user: CurrentUser, session: SessionDep):
    likes = session.exec(
        select(Like).where(Like.user_id == user.id).order_by(col(Like.created_at).desc())
    ).all()

    # Her beğeni için ayrı sorgu yerine (N+1 sorunu) yer ve etkinlikleri toplu çekiyoruz
    place_ids = [l.item_id for l in likes if l.kind == LikeKind.place]
    event_ids = [l.item_id for l in likes if l.kind == LikeKind.event]
    places = {p.id: p for p in session.exec(select(Place).where(col(Place.id).in_(place_ids))).all()}
    events = {
        e.id: e
        for e in session.exec(select(Event).where(col(Event.id).in_(event_ids))).all()
        if e.status == EventStatus.approved
    }

    result = []
    for like in likes:
        if like.kind == LikeKind.place and like.item_id in places:
            result.append(LikedItem(kind=like.kind, liked_at=like.created_at, place=places[like.item_id]))
        elif like.kind == LikeKind.event and like.item_id in events:
            result.append(LikedItem(kind=like.kind, liked_at=like.created_at, event=events[like.item_id]))
        # silinmiş ya da yayından kalkmış öğeler listede görünmez
    return result


@router.put("/{kind}/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Beğen")
def like(kind: LikeKind, item_id: int, user: CurrentUser, session: SessionDep):
    if not _item_exists(session, kind, item_id):
        raise HTTPException(status_code=404, detail="Beğenilecek öğe bulunamadı")
    session.add(Like(user_id=user.id, kind=kind, item_id=item_id))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # zaten beğenilmiş: PUT aynı isteği tekrar etmeye izin verir (idempotent)


@router.delete("/{kind}/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Beğeniyi geri al")
def unlike(kind: LikeKind, item_id: int, user: CurrentUser, session: SessionDep):
    existing = session.exec(
        select(Like).where(Like.user_id == user.id, Like.kind == kind, Like.item_id == item_id)
    ).first()
    if existing is not None:
        session.delete(existing)
        session.commit()
