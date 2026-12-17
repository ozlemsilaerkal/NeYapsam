"""Birden fazla yerde kullanılan sorgu parçaları."""

from datetime import datetime

from sqlmodel import and_, col, or_

from app.models import Event, EventStatus


def event_not_finished(now: datetime):
    """Henüz bitmemiş: bitişi ileride olanlar (şu an devam edenler dahil)
    ya da bitişi belli değilse başlangıcı ileride olanlar."""
    return or_(
        col(Event.ends_at) >= now,
        and_(col(Event.ends_at).is_(None), col(Event.starts_at) >= now),
    )


def event_is_public():
    """Herkese gösterilebilir: sadece admin onaylı etkinlikler."""
    return col(Event.status) == EventStatus.approved
