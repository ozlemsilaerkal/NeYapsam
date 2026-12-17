"""Öneri skoru (kural tabanlı, öğrenme yok).

    skor = zevk uyumu + hava bonusu/cezası + mod uyumu (enerji, bütçe, grup) − λ · mesafe(km)

Her bileşen ayrı bir Component olarak tutulur; böylece hem toplam skor hem de
"neden bu?" metni (en çok katkı veren 2 olumlu bileşen) aynı veriden üretilir.

Bu modül veritabanına ya da internete dokunmaz: sadece girdi alıp çıktı verir.
Bu yüzden tests/test_scoring.py ile kolayca test edilir.
"""

from dataclasses import dataclass, field
from datetime import datetime

# ---------- Ağırlıklar (ayarlamak için tek yer) ----------

LAMBDA_PER_KM = 0.1          # her km için ceza: 10 km uzak = -1 puan
W_TASTE = 2.0                # sevdiğin kategori
W_SUNNY_OUTDOOR = 1.0        # güneşli havada dış mekan
W_BAD_WEATHER_OUTDOOR = -2.5 # yağmur/kar/fırtınada dış mekan
W_BAD_WEATHER_INDOOR = 0.5   # kötü havada iç mekan
W_DARK_OUTDOOR = -1.0        # karanlıkta dış mekan
W_SUNSET_VIEWPOINT = 1.5     # gün batımına az kalmışken seyir noktası
SUNSET_WINDOW_MIN = 120      # "az kalmış" = en fazla bu kadar dakika
W_ENERGY_MATCH = 1.0         # enerji seviyen tam uyuyor
W_ENERGY_MISMATCH = -1.0     # enerji seviyen çok farklı (düşük ↔ yüksek)
W_BUDGET_OK = 0.5            # bütçe içinde
W_BUDGET_OVER_PER_LEVEL = -1.0  # bütçeyi aşan her fiyat basamağı için
W_GROUP_FIT = 0.5            # yalnız/grup durumuna uygun
CLOSE_DISTANCE_KM = 1.0      # bu kadar yakınsa "yakın" da bir neden olabilir

ENERGY_ORDER = {"low": 0, "medium": 1, "high": 2}
PRICE_ORDER = {"free": 0, "cheap": 1, "moderate": 2, "expensive": 3}

# Etkinlik ücretini (TL) fiyat basamağına çevirme eşikleri (ayarlanabilir)
EVENT_PRICE_CHEAP_MAX_TL = 200
EVENT_PRICE_MODERATE_MAX_TL = 500

GROUP_FRIENDLY = {"quiz_night", "game_night", "sport", "beach", "park", "music"}
SOLO_FRIENDLY = {"cafe", "museum", "painting", "nature", "viewpoint", "history", "workshop"}

TASTE_TEXT = {
    "cafe": "kafeleri seviyorsun",
    "nature": "doğayı seviyorsun",
    "beach": "denizi seviyorsun",
    "history": "tarihi yerleri seviyorsun",
    "museum": "müzeleri seviyorsun",
    "viewpoint": "manzarayı seviyorsun",
    "park": "parkları seviyorsun",
    "sport": "sporu seviyorsun",
    "quiz_night": "quiz gecelerini seviyorsun",
    "painting": "boyama atölyelerini seviyorsun",
    "game_night": "oyun gecelerini seviyorsun",
    "music": "müziği seviyorsun",
    "workshop": "atölyeleri seviyorsun",
}


# ---------- Girdi / çıktı veri yapıları ----------


@dataclass
class Candidate:
    """Skorlanacak bir yer ya da etkinlik (veritabanı modelinden bağımsız)."""
    category: str
    is_outdoor: bool
    price_level: str   # free / cheap / moderate / expensive
    energy_level: str  # low / medium / high
    is_viewpoint: bool = False


@dataclass
class UserPrefs:
    likes: set[str]
    energy: str    # low / medium / high
    budget: str    # kullanıcının çıkabileceği en yüksek fiyat basamağı
    group: bool    # True = arkadaşlarla, False = yalnız


@dataclass
class WeatherSnapshot:
    """Adayın gerçekleşeceği andaki hava (yer için şimdi, etkinlik için başlangıç saati)."""
    is_sunny: bool
    is_bad_for_outdoor: bool
    is_day: bool
    when_text: str = "bugün"            # metinde: "bugün hava güneşli" / "o saatte hava güneşli"
    minutes_until_sunset: int | None = None


@dataclass
class Component:
    name: str
    value: float
    reason: str | None = None  # sadece olumlu bileşenlerin bir açıklaması olur


@dataclass
class ScoreResult:
    score: float
    components: list[Component] = field(default_factory=list)
    reason: str = ""

    def breakdown(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for c in self.components:
            totals[c.name] = round(totals.get(c.name, 0.0) + c.value, 2)
        return totals


# ---------- Yardımcılar ----------


def event_price_level(price_tl: int | None) -> str:
    if not price_tl:
        return "free"
    if price_tl <= EVENT_PRICE_CHEAP_MAX_TL:
        return "cheap"
    if price_tl <= EVENT_PRICE_MODERATE_MAX_TL:
        return "moderate"
    return "expensive"


def format_distance(km: float) -> str:
    if km < 1:
        return f"{round(km * 1000 / 50) * 50:.0f} m"  # 50 m'ye yuvarla
    return f"{km:.1f}".replace(".", ",") + " km"


# ---------- Bileşenler ----------


def taste_component(c: Candidate, prefs: UserPrefs) -> list[Component]:
    if c.category in prefs.likes:
        text = TASTE_TEXT.get(c.category, "bu tür yerleri seviyorsun")
        return [Component("taste", W_TASTE, text)]
    return []


def weather_component(c: Candidate, w: WeatherSnapshot | None) -> list[Component]:
    if w is None:  # hava durumu alınamadıysa bu bileşen hiç etki etmez
        return []
    result = []
    if c.is_outdoor:
        if w.is_bad_for_outdoor:
            result.append(Component("weather", W_BAD_WEATHER_OUTDOOR))
        elif w.is_sunny and w.is_day:
            result.append(Component("weather", W_SUNNY_OUTDOOR, f"{w.when_text} hava güneşli ☀️"))
        if not w.is_day:
            result.append(Component("weather", W_DARK_OUTDOOR))
    elif w.is_bad_for_outdoor:
        result.append(Component("weather", W_BAD_WEATHER_INDOOR, "kötü havada içeride keyifli olur ☔"))

    if (
        c.is_viewpoint
        and w.minutes_until_sunset is not None
        and 0 < w.minutes_until_sunset <= SUNSET_WINDOW_MIN
        and not w.is_bad_for_outdoor
    ):
        result.append(
            Component("sunset", W_SUNSET_VIEWPOINT, f"gün batımına {w.minutes_until_sunset} dk var 🌅")
        )
    return result


def mood_component(c: Candidate, prefs: UserPrefs) -> list[Component]:
    result = []

    energy_gap = abs(ENERGY_ORDER[c.energy_level] - ENERGY_ORDER[prefs.energy])
    if energy_gap == 0:
        result.append(Component("energy", W_ENERGY_MATCH, "bugünkü enerjine uygun"))
    elif energy_gap == 2:
        result.append(Component("energy", W_ENERGY_MISMATCH))

    over_budget = PRICE_ORDER[c.price_level] - PRICE_ORDER[prefs.budget]
    if over_budget <= 0:
        text = "ücret ödemeden gidebilirsin" if c.price_level == "free" else "bütçene uygun"
        result.append(Component("budget", W_BUDGET_OK, text))
    else:
        result.append(Component("budget", W_BUDGET_OVER_PER_LEVEL * over_budget))

    if prefs.group and c.category in GROUP_FRIENDLY:
        result.append(Component("group", W_GROUP_FIT, "arkadaşlarla gitmeye çok uygun"))
    elif not prefs.group and c.category in SOLO_FRIENDLY:
        result.append(Component("group", W_GROUP_FIT, "tek başına da keyifli"))

    return result


def distance_component(distance_km: float) -> list[Component]:
    return [Component("distance", -LAMBDA_PER_KM * distance_km)]


# ---------- Ana fonksiyon ----------


def build_reason(components: list[Component], distance_km: float) -> str:
    """En çok katkı veren 2 olumlu bileşenden kısa bir cümle kurar."""
    positives = sorted(
        (c for c in components if c.value > 0 and c.reason),
        key=lambda c: c.value,
        reverse=True,
    )
    parts = [c.reason for c in positives[:2]]
    if len(parts) < 2 and distance_km <= CLOSE_DISTANCE_KM:
        parts.append(f"sadece {format_distance(distance_km)} uzakta")
    if not parts:
        parts.append(f"{format_distance(distance_km)} uzakta, keşfetmeye değer")
    sentence = " ve ".join(parts)
    return sentence[0].upper() + sentence[1:]


def score_candidate(
    candidate: Candidate,
    prefs: UserPrefs,
    weather: WeatherSnapshot | None,
    distance_km: float,
) -> ScoreResult:
    components = (
        taste_component(candidate, prefs)
        + weather_component(candidate, weather)
        + mood_component(candidate, prefs)
        + distance_component(distance_km)
    )
    total = round(sum(c.value for c in components), 2)
    return ScoreResult(score=total, components=components, reason=build_reason(components, distance_km))


def hour_key(moment: datetime) -> datetime:
    """Saatlik tahminde eşleştirmek için zamanı saat başına yuvarlar."""
    return moment.replace(minute=0, second=0, microsecond=0)
