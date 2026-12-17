from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PlaceCategory(str, Enum):
    cafe = "cafe"
    nature = "nature"
    beach = "beach"
    history = "history"
    museum = "museum"
    viewpoint = "viewpoint"
    park = "park"
    sport = "sport"


class EventCategory(str, Enum):
    quiz_night = "quiz_night"
    painting = "painting"
    game_night = "game_night"
    music = "music"
    workshop = "workshop"
    other = "other"


class PriceLevel(str, Enum):
    free = "free"
    cheap = "cheap"
    moderate = "moderate"
    expensive = "expensive"


class EnergyLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class PlaceSource(str, Enum):
    curated = "curated"  # senin elle eklediğin (örn. Mobolla)
    osm = "osm"          # OpenStreetMap'ten gelen


class Place(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    description: Optional[str] = None
    category: PlaceCategory
    latitude: float
    longitude: float
    is_outdoor: bool = False
    price_level: PriceLevel = PriceLevel.free
    energy_level: EnergyLevel = EnergyLevel.low
    source: PlaceSource = PlaceSource.curated
    osm_id: Optional[int] = Field(default=None, unique=True)
    image_url: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)


class Event(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    description: Optional[str] = None
    category: EventCategory
    venue_name: str
    latitude: float
    longitude: float
    starts_at: datetime
    ends_at: Optional[datetime] = None
    price_tl: Optional[int] = None  # None = ücretsiz
    is_outdoor: bool = False
    energy_level: EnergyLevel = EnergyLevel.low
    source_url: Optional[str] = None  # örn. Instagram paylaşımının linki
    image_url: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)
