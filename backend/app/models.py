"""Veritabanı tabloları ve API şemaları.

Her kaynak için birkaç sınıf var:
  XBase    -> ortak alanlar ve doğrulama kuralları (tablo değil)
  X        -> veritabanı tablosu (table=True)
  XCreate  -> POST ile gelen veri
  XUpdate  -> PATCH ile gelen veri (tüm alanlar isteğe bağlı)
  XPublic  -> API'nin döndürdüğü veri (id ve created_at dahil)
"""

from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional

from pydantic import field_validator, model_validator
from sqlalchemy import DateTime, UniqueConstraint
from sqlalchemy.types import TypeDecorator
from sqlmodel import Field, SQLModel

# Türkiye 2016'dan beri yıl boyu UTC+3 kullanıyor (yaz saati yok)
TURKEY_TZ = timezone(timedelta(hours=3), name="TRT")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """SQLite saat dilimi saklayamaz. Biz de her zamanı UTC'ye çevirip saklıyoruz,
    okurken tekrar 'bu UTC' etiketini ekliyoruz. Böylece karşılaştırmalar hep doğru olur."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):  # Python -> veritabanı
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=TURKEY_TZ)
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value, dialect):  # veritabanı -> Python
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc)


def _reject_explicit_nulls(model: SQLModel, required: set[str]) -> None:
    """PATCH'te {"name": null} gibi zorunlu bir alanı boşaltma girişimini engeller."""
    for field in model.model_fields_set & required:
        if getattr(model, field) is None:
            raise ValueError(f"'{field}' alanı boş (null) olamaz")


# ---------- Enum'lar ----------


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


class OsmType(str, Enum):
    # OSM'de her türün numaraları ayrıdır: node/123 ile way/123 farklı yerler olabilir
    node = "node"
    way = "way"
    relation = "relation"


def check_url(value: Optional[str]) -> Optional[str]:
    """Bağlantı alanları sadece web adresi ya da sunucunun kendi yüklemeleri olabilir.
    ("javascript:..." gibi adresler uygulamada açılınca zararlı olabilir.)"""
    if value is None:
        return None
    value = value.strip()
    if not value.startswith(("https://", "http://", "/uploads/")):
        raise ValueError("Bağlantı http:// veya https:// ile başlamalı")
    return value


def check_osm_pair(osm_type, osm_id) -> None:
    if (osm_type is None) != (osm_id is None):
        raise ValueError("osm_type ve osm_id birlikte verilmeli (ya ikisi de ya hiçbiri)")


# ---------- Kullanıcılar ----------


class UserRole(str, Enum):
    seeker = "seeker"        # etkinlik/yer arayan
    organizer = "organizer"  # etkinlik düzenleyen


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=254)  # her zaman küçük harfle saklanır
    password_hash: str  # Argon2 özeti; şifrenin kendisi hiçbir yerde saklanmaz
    display_name: str = Field(max_length=60)
    role: UserRole = UserRole.seeker
    # Artınca kullanıcının tüm eski token'ları geçersiz olur ("tüm cihazlardan çık", şifre değişikliği)
    token_version: int = 0
    # Admin yetkisi API'den ASLA verilemez; sadece sunucuda: python -m scripts.make_admin <e-posta>
    is_admin: bool = False
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)


class UserPublic(SQLModel):
    """API'nin döndürdüğü kullanıcı bilgisi (şifre özeti ve token_version ASLA dışarı çıkmaz)."""
    id: int
    email: str
    display_name: str
    role: UserRole
    is_admin: bool = False
    created_at: datetime


# ---------- Yerler ----------


class PlaceBase(SQLModel):
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: PlaceCategory
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    is_outdoor: bool = False
    price_level: PriceLevel = PriceLevel.free
    energy_level: EnergyLevel = EnergyLevel.low
    source: PlaceSource = PlaceSource.curated
    osm_type: Optional[OsmType] = None
    osm_id: Optional[int] = None
    image_url: Optional[str] = Field(default=None, max_length=500)
    # Fotoğraf başkasınınsa lisansın istediği atıf (ör. "Foto: Ali Veli, CC BY-SA 4.0, Wikimedia Commons")
    image_attribution: Optional[str] = Field(default=None, max_length=300)

    @field_validator("image_url")
    @classmethod
    def valid_image_url(cls, value):
        return check_url(value)

    @model_validator(mode="after")
    def osm_pair(self):
        check_osm_pair(self.osm_type, self.osm_id)
        return self


class Place(PlaceBase, table=True):
    # Aynı OSM kaydı (tür + numara) iki kez eklenemez
    __table_args__ = (UniqueConstraint("osm_type", "osm_id", name="uq_place_osm"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)


class PlaceCreate(PlaceBase):
    pass


class PlacePublic(PlaceBase):
    id: int
    created_at: datetime


class PlaceUpdate(SQLModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: Optional[PlaceCategory] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    is_outdoor: Optional[bool] = None
    price_level: Optional[PriceLevel] = None
    energy_level: Optional[EnergyLevel] = None
    source: Optional[PlaceSource] = None
    osm_type: Optional[OsmType] = None
    osm_id: Optional[int] = None
    image_url: Optional[str] = Field(default=None, max_length=500)
    image_attribution: Optional[str] = Field(default=None, max_length=300)

    @field_validator("image_url")
    @classmethod
    def valid_image_url(cls, value):
        return check_url(value)

    @model_validator(mode="after")
    def no_null_required(self):
        _reject_explicit_nulls(
            self,
            {"name", "category", "latitude", "longitude", "is_outdoor",
             "price_level", "energy_level", "source"},
        )
        return self


# ---------- Etkinlikler ----------


def _assume_turkey_time(value: Optional[datetime]) -> Optional[datetime]:
    """Saat dilimi yazılmamış zamanları ("2026-12-20T19:00") Türkiye saati kabul eder."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=TURKEY_TZ)
    return value


class EventBase(SQLModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: EventCategory
    venue_name: str = Field(min_length=1, max_length=200)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    starts_at: datetime = Field(sa_type=UTCDateTime)
    ends_at: Optional[datetime] = Field(default=None, sa_type=UTCDateTime)
    price_tl: Optional[int] = Field(default=None, ge=0)  # None = ücretsiz
    is_outdoor: bool = False
    energy_level: EnergyLevel = EnergyLevel.low
    source_url: Optional[str] = Field(default=None, max_length=500)  # örn. Instagram paylaşımının linki
    image_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def assume_turkey_time(cls, value):
        return _assume_turkey_time(value)

    @field_validator("source_url", "image_url")
    @classmethod
    def valid_urls(cls, value):
        return check_url(value)

    @model_validator(mode="after")
    def ends_after_start(self):
        if self.ends_at is not None and self.ends_at <= self.starts_at:
            raise ValueError("Bitiş zamanı (ends_at) başlangıçtan (starts_at) sonra olmalı")
        return self


class EventStatus(str, Enum):
    pending = "pending"    # organizatör ekledi, admin onayı bekliyor (kimse görmez)
    approved = "approved"  # yayında
    rejected = "rejected"  # admin reddetti (sadece organizatörü görür, nedeniyle)


class Event(EventBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    # None = admin ekledi. Organizatör hesabı silinirse etkinlikleri de silinir (CASCADE).
    organizer_id: Optional[int] = Field(default=None, foreign_key="user.id", ondelete="CASCADE", index=True)
    status: EventStatus = Field(default=EventStatus.approved, index=True)
    rejection_reason: Optional[str] = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)


class EventCreate(EventBase):
    pass


class EventPublic(EventBase):
    id: int
    created_at: datetime


class EventOrganizerView(EventPublic):
    """Organizatörün kendi etkinliklerinde gördüğü ek bilgiler."""
    status: EventStatus
    rejection_reason: Optional[str]


class EventUpdate(SQLModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: Optional[EventCategory] = None
    venue_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    price_tl: Optional[int] = Field(default=None, ge=0)
    is_outdoor: Optional[bool] = None
    energy_level: Optional[EnergyLevel] = None
    source_url: Optional[str] = Field(default=None, max_length=500)
    image_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def assume_turkey_time(cls, value):
        return _assume_turkey_time(value)

    @field_validator("source_url", "image_url")
    @classmethod
    def valid_urls(cls, value):
        return check_url(value)

    @model_validator(mode="after")
    def no_null_required(self):
        _reject_explicit_nulls(
            self,
            {"title", "category", "venue_name", "latitude", "longitude",
             "starts_at", "is_outdoor", "energy_level"},
        )
        return self


# ---------- Beğeniler ----------


class LikeKind(str, Enum):
    place = "place"
    event = "event"


class Like(SQLModel, table=True):
    # Aynı kullanıcı aynı şeyi iki kez beğenemez
    __table_args__ = (UniqueConstraint("user_id", "kind", "item_id", name="uq_like"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", ondelete="CASCADE", index=True)
    kind: LikeKind
    item_id: int  # Place.id ya da Event.id (kind'a göre)
    created_at: datetime = Field(default_factory=utcnow, sa_type=UTCDateTime)
