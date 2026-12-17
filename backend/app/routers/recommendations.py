from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlmodel import Session, and_, col, select

from app.database import get_session
from app.models import (
    EnergyLevel,
    Event,
    EventCategory,
    Place,
    PlaceCategory,
    PriceLevel,
    utcnow,
)
from app.queries import event_is_public, event_not_finished
from app.recommendation.geo import bounding_box, haversine_km
from app.recommendation.scoring import (
    Candidate,
    UserPrefs,
    WeatherSnapshot,
    event_price_level,
    hour_key,
    score_candidate,
)
from app.services.weather import (
    BAD_FOR_OUTDOOR,
    WeatherCondition,
    WeatherReport,
    WeatherUnavailable,
    get_weather,
)

router = APIRouter(prefix="/recommendations", tags=["Öneriler"])

SessionDep = Annotated[Session, Depends(get_session)]

EVENT_LOOKAHEAD_DAYS = 7  # "bugün ya da hafta sonu": en fazla 1 hafta sonrasındaki etkinlikler
SUNNY = {WeatherCondition.clear, WeatherCondition.partly_cloudy}
VALID_LIKES = {c.value for c in PlaceCategory} | {c.value for c in EventCategory}


class WeatherSummary(BaseModel):
    condition: WeatherCondition
    condition_tr: str
    temperature_c: float
    minutes_until_sunset: int | None


class RecommendationItem(BaseModel):
    kind: Literal["place", "event"]
    id: int
    title: str
    category: str
    latitude: float
    longitude: float
    distance_km: float
    is_outdoor: bool
    price_level: PriceLevel
    energy_level: EnergyLevel
    score: float
    reason: str
    score_breakdown: dict[str, float]
    # sadece etkinliklerde dolu
    venue_name: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    price_tl: int | None = None
    # sadece yerlerde dolu
    description: str | None = None
    image_url: str | None = None
    image_attribution: str | None = None  # fotoğraf lisansının istediği atıf


class RecommendationResponse(BaseModel):
    weather: WeatherSummary | None  # hava servisi kapalıysa null; öneriler yine de gelir
    items: list[RecommendationItem]


def parse_likes(raw: str | None) -> set[str]:
    if not raw:
        return set()
    likes = {part.strip() for part in raw.split(",") if part.strip()}
    unknown = likes - VALID_LIKES
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Bilinmeyen kategori: {', '.join(sorted(unknown))}. "
                   f"Geçerli olanlar: {', '.join(sorted(VALID_LIKES))}",
        )
    return likes


def snapshot_now(report: WeatherReport) -> WeatherSnapshot:
    return WeatherSnapshot(
        is_sunny=report.current.condition in SUNNY,
        is_bad_for_outdoor=report.current.is_bad_for_outdoor,
        is_day=report.current.is_day,
        when_text="bugün",
        minutes_until_sunset=report.minutes_until_sunset,
    )


def snapshot_at(report: WeatherReport, moment: datetime) -> WeatherSnapshot | None:
    """Etkinliğin başlayacağı saatteki hava. 24 saatlik tahminin dışındaysa None (bilinmiyor)."""
    target = hour_key(moment)
    for hour in report.hourly:
        if hour.time == target:
            return WeatherSnapshot(
                is_sunny=hour.condition in SUNNY,
                is_bad_for_outdoor=hour.condition in BAD_FOR_OUTDOOR,
                is_day=hour.is_day,
                when_text="o saatte",
            )
    return None


@router.get("", response_model=RecommendationResponse, summary="Kişiye özel öneriler")
def recommendations(
    session: SessionDep,
    lat: Annotated[float, Query(ge=-90, le=90, description="Kullanıcının enlemi")],
    lon: Annotated[float, Query(ge=-180, le=180, description="Kullanıcının boylamı")],
    energy: Annotated[EnergyLevel, Query(description="Bugünkü enerjin")] = EnergyLevel.medium,
    budget: Annotated[PriceLevel, Query(description="Çıkabileceğin en yüksek fiyat")] = PriceLevel.moderate,
    group: Annotated[bool, Query(description="Arkadaşlarla mı (true) yalnız mı (false)")] = False,
    likes: Annotated[str | None, Query(description="Virgülle ayrılmış kategoriler, örn. cafe,nature")] = None,
    max_distance_km: Annotated[float, Query(gt=0, le=100)] = 30,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    prefs = UserPrefs(
        likes=parse_likes(likes), energy=energy.value, budget=budget.value, group=group
    )

    try:
        report = get_weather(lat, lon)
    except WeatherUnavailable:
        report = None  # hava olmadan da öneri verebiliriz, sadece o bileşen 0 olur

    # Önce kaba bir kare alanla veritabanında süz, kesin mesafeyi sonra Haversine ile hesapla
    min_lat, max_lat, min_lon, max_lon = bounding_box(lat, lon, max_distance_km)

    def in_box(model):
        return and_(
            col(model.latitude).between(min_lat, max_lat),
            col(model.longitude).between(min_lon, max_lon),
        )

    items: list[RecommendationItem] = []

    # --- Yerler ---
    weather_now = snapshot_now(report) if report else None
    for place in session.exec(select(Place).where(in_box(Place))).all():
        distance = haversine_km(lat, lon, place.latitude, place.longitude)
        if distance > max_distance_km:  # kare alanın köşeleri dairenin dışında kalır
            continue
        candidate = Candidate(
            category=place.category.value,
            is_outdoor=place.is_outdoor,
            price_level=place.price_level.value,
            energy_level=place.energy_level.value,
            is_viewpoint=place.category == PlaceCategory.viewpoint,
        )
        result = score_candidate(candidate, prefs, weather_now, distance)
        items.append(RecommendationItem(
            kind="place", id=place.id, title=place.name, category=place.category.value,
            latitude=place.latitude, longitude=place.longitude,
            distance_km=round(distance, 2), is_outdoor=place.is_outdoor,
            price_level=place.price_level, energy_level=place.energy_level,
            score=result.score, reason=result.reason, score_breakdown=result.breakdown(),
            description=place.description, image_url=place.image_url,
            image_attribution=place.image_attribution,
        ))

    # --- Etkinlikler: bitmemiş ve en geç EVENT_LOOKAHEAD_DAYS gün içinde başlayanlar ---
    now = utcnow()
    soon = col(Event.starts_at) <= now + timedelta(days=EVENT_LOOKAHEAD_DAYS)
    statement = select(Event).where(in_box(Event), event_is_public(), event_not_finished(now), soon)
    for event in session.exec(statement).all():
        distance = haversine_km(lat, lon, event.latitude, event.longitude)
        if distance > max_distance_km:
            continue
        price_level = event_price_level(event.price_tl)
        candidate = Candidate(
            category=event.category.value,
            is_outdoor=event.is_outdoor,
            price_level=price_level,
            energy_level=event.energy_level.value,
        )
        # Başlamış bir etkinlik için şimdiki hava, başlamamışsa başlangıç saatindeki hava
        if report is None:
            weather = None
        elif event.starts_at <= now:
            weather = snapshot_now(report)
        else:
            weather = snapshot_at(report, event.starts_at)
        result = score_candidate(candidate, prefs, weather, distance)
        items.append(RecommendationItem(
            kind="event", id=event.id, title=event.title, category=event.category.value,
            latitude=event.latitude, longitude=event.longitude,
            distance_km=round(distance, 2), is_outdoor=event.is_outdoor,
            price_level=PriceLevel(price_level), energy_level=event.energy_level,
            score=result.score, reason=result.reason, score_breakdown=result.breakdown(),
            venue_name=event.venue_name, starts_at=event.starts_at, ends_at=event.ends_at,
            price_tl=event.price_tl, image_url=event.image_url,
        ))

    # En yüksek skor önce; eşitlikte yakın olan önce
    items.sort(key=lambda item: (-item.score, item.distance_km))

    weather_summary = None
    if report is not None:
        weather_summary = WeatherSummary(
            condition=report.current.condition,
            condition_tr=report.current.condition_tr,
            temperature_c=report.current.temperature_c,
            minutes_until_sunset=report.minutes_until_sunset,
        )
    return RecommendationResponse(weather=weather_summary, items=items[:limit])
