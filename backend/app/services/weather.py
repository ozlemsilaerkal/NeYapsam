"""Open-Meteo'dan hava durumu: şu anki durum, saatlik tahmin, gün doğumu/batımı.

Open-Meteo ücretsiz ve API anahtarı istemiyor. Yine de her istekte ona gitmemek için
sonuçları kısa süre (CACHE_TTL_SECONDS) bellekte tutuyoruz:
  - uygulama daha hızlı cevap verir,
  - ücretsiz servise gereksiz yük bindirmeyiz,
  - hava durumu zaten dakikalar içinde değişmez.
"""

import threading
import time
from datetime import datetime, timedelta, timezone
from enum import Enum

import httpx
from pydantic import BaseModel

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_TTL_SECONDS = 15 * 60
FORECAST_HOURS = 24


class WeatherCondition(str, Enum):
    clear = "clear"
    partly_cloudy = "partly_cloudy"
    cloudy = "cloudy"
    fog = "fog"
    drizzle = "drizzle"
    rain = "rain"
    snow = "snow"
    thunderstorm = "thunderstorm"


# Açık hava etkinliği için kötü sayılan durumlar (öneri motorunda ceza için kullanılacak)
BAD_FOR_OUTDOOR = {
    WeatherCondition.drizzle,
    WeatherCondition.rain,
    WeatherCondition.snow,
    WeatherCondition.thunderstorm,
}

CONDITION_TR = {
    WeatherCondition.clear: "Açık",
    WeatherCondition.partly_cloudy: "Parçalı bulutlu",
    WeatherCondition.cloudy: "Kapalı",
    WeatherCondition.fog: "Sisli",
    WeatherCondition.drizzle: "Çiseleme",
    WeatherCondition.rain: "Yağmurlu",
    WeatherCondition.snow: "Karlı",
    WeatherCondition.thunderstorm: "Gök gürültülü fırtına",
}


def condition_from_code(code: int) -> WeatherCondition:
    """WMO hava kodunu (Open-Meteo'nun 'weather_code' alanı) sade bir duruma çevirir.
    Kod tablosu: https://open-meteo.com/en/docs (sayfanın altında 'WMO Weather interpretation codes')."""
    if code == 0:
        return WeatherCondition.clear
    if code in (1, 2):
        return WeatherCondition.partly_cloudy
    if code == 3:
        return WeatherCondition.cloudy
    if code in (45, 48):
        return WeatherCondition.fog
    if 51 <= code <= 57:
        return WeatherCondition.drizzle
    if 61 <= code <= 67 or 80 <= code <= 82:
        return WeatherCondition.rain
    if 71 <= code <= 77 or code in (85, 86):
        return WeatherCondition.snow
    if code >= 95:
        return WeatherCondition.thunderstorm
    return WeatherCondition.cloudy  # bilinmeyen kod: tarafsız bir değer


# ---------- API'nin döndüreceği şemalar ----------


class CurrentWeather(BaseModel):
    time: datetime
    temperature_c: float
    precipitation_mm: float
    weather_code: int
    condition: WeatherCondition
    condition_tr: str
    is_day: bool
    is_bad_for_outdoor: bool


class HourlyWeather(BaseModel):
    time: datetime
    temperature_c: float
    precipitation_probability: int | None
    weather_code: int
    condition: WeatherCondition
    is_day: bool


class WeatherReport(BaseModel):
    latitude: float
    longitude: float
    fetched_at: datetime
    current: CurrentWeather
    hourly: list[HourlyWeather]
    sunrise: datetime
    sunset: datetime
    minutes_until_sunset: int | None  # güneş battıysa None


class WeatherUnavailable(Exception):
    """Open-Meteo'ya ulaşılamadığında fırlatılır."""


# ---------- Open-Meteo yanıtını çözümleme (saf fonksiyon, internete çıkmaz, test edilebilir) ----------


def parse_open_meteo(data: dict, now: datetime) -> WeatherReport:
    # Open-Meteo saatleri istediğimiz saat diliminde ama dilim bilgisi olmadan döndürüyor
    # ("2026-12-17T15:00"); utc_offset_seconds ile dilimi biz ekliyoruz.
    tz = timezone(timedelta(seconds=data["utc_offset_seconds"]))

    def parse_time(text: str) -> datetime:
        return datetime.fromisoformat(text).replace(tzinfo=tz)

    cur = data["current"]
    current_condition = condition_from_code(cur["weather_code"])
    current = CurrentWeather(
        time=parse_time(cur["time"]),
        temperature_c=cur["temperature_2m"],
        precipitation_mm=cur["precipitation"],
        weather_code=cur["weather_code"],
        condition=current_condition,
        condition_tr=CONDITION_TR[current_condition],
        is_day=bool(cur["is_day"]),
        is_bad_for_outdoor=current_condition in BAD_FOR_OUTDOOR,
    )

    # Sadece şu anki saatten itibaren FORECAST_HOURS saat
    h = data["hourly"]
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    hourly = []
    for i, text in enumerate(h["time"]):
        t = parse_time(text)
        if t < current_hour:
            continue
        hourly.append(
            HourlyWeather(
                time=t,
                temperature_c=h["temperature_2m"][i],
                precipitation_probability=h["precipitation_probability"][i],
                weather_code=h["weather_code"][i],
                condition=condition_from_code(h["weather_code"][i]),
                is_day=bool(h["is_day"][i]),
            )
        )
        if len(hourly) == FORECAST_HOURS:
            break

    # daily listesinin ilk elemanı bugün
    sunrise = parse_time(data["daily"]["sunrise"][0])
    sunset = parse_time(data["daily"]["sunset"][0])

    return WeatherReport(
        latitude=data["latitude"],
        longitude=data["longitude"],
        fetched_at=now,
        current=current,
        hourly=hourly,
        sunrise=sunrise,
        sunset=sunset,
        minutes_until_sunset=None,  # get_weather her çağrıda güncel değeri hesaplar
    )


def minutes_until(target: datetime, now: datetime) -> int | None:
    if target <= now:
        return None
    return int((target - now).total_seconds() // 60)


# ---------- Önbellek ----------

# Anahtar: koordinatlar 2 ondalığa yuvarlanmış hali (~1 km). Yakın konumlar aynı kaydı paylaşır.
_cache: dict[tuple[float, float], tuple[float, WeatherReport]] = {}
# FastAPI normal (async olmayan) endpoint'leri birden fazla thread'de çalıştırır; kilit çakışmayı önler
_cache_lock = threading.Lock()


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _fetch_from_open_meteo(lat: float, lon: float) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,precipitation,weather_code,is_day",
        "hourly": "temperature_2m,precipitation_probability,weather_code,is_day",
        "daily": "sunrise,sunset",
        "timezone": "Europe/Istanbul",
        "forecast_days": 2,  # gece geç saatte de önümüzdeki 24 saat dolsun
    }
    try:
        response = httpx.get(OPEN_METEO_URL, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as err:
        raise WeatherUnavailable(f"Open-Meteo'ya ulaşılamadı: {err}") from err


def get_weather(lat: float, lon: float) -> WeatherReport:
    key = (round(lat, 2), round(lon, 2))
    now_mono = time.monotonic()  # saat ayarı değişse bile geriye gitmeyen sayaç

    with _cache_lock:
        cached = _cache.get(key)
    if cached is not None and now_mono - cached[0] < CACHE_TTL_SECONDS:
        report = cached[1]
    else:
        report = parse_open_meteo(_fetch_from_open_meteo(*key), datetime.now(timezone.utc))
        with _cache_lock:
            _cache[key] = (now_mono, report)

    # Gün batımına kalan süre önbellekten gelse bile her istekte yeniden hesaplanır
    return report.model_copy(
        update={"minutes_until_sunset": minutes_until(report.sunset, datetime.now(timezone.utc))}
    )
