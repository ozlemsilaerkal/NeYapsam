"""pytest'in ortak ayarları. Buradaki 'fixture'lar test fonksiyonlarına parametre olarak verilir.

ÖNEMLİ: Ortam değişkenleri, app import edilmeden ÖNCE ayarlanmalı; çünkü app/config.py
değerleri import anında okur. Bu yüzden en üstte duruyorlar.
"""

import os
import tempfile
from pathlib import Path

_tmp_dir = Path(tempfile.mkdtemp(prefix="neyapsam-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir / 'test.db'}"
os.environ["ADMIN_KEY"] = "test-anahtari"
os.environ["JWT_SECRET"] = "test-icin-en-az-otuz-iki-karakterlik-gizli-anahtar"
os.environ["UPLOAD_DIR"] = str(_tmp_dir / "uploads")

from datetime import datetime, timedelta, timezone  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.ratelimit import login_limiter, register_limiter  # noqa: E402
from app.services.weather import (  # noqa: E402
    CONDITION_TR,
    BAD_FOR_OUTDOOR,
    CurrentWeather,
    HourlyWeather,
    WeatherCondition,
    WeatherReport,
)

ADMIN_HEADERS = {"X-Admin-Key": "test-anahtari"}


@pytest.fixture(autouse=True)
def clean_db():
    """Her testten önce tabloları ve deneme sınırlayıcıları sıfırla; testler birbirini etkilemesin."""
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    login_limiter.reset()
    register_limiter.reset()
    yield


@pytest.fixture
def session():
    with Session(engine) as s:
        yield s


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def make_weather(
    condition: WeatherCondition = WeatherCondition.clear,
    is_day: bool = True,
    minutes_until_sunset: int | None = 180,
) -> WeatherReport:
    """İnternete çıkmadan kullanılacak sahte hava raporu (24 saat boyunca aynı hava)."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    current = CurrentWeather(
        time=now, temperature_c=20, precipitation_mm=0, weather_code=0,
        condition=condition, condition_tr=CONDITION_TR[condition], is_day=is_day,
        is_bad_for_outdoor=condition in BAD_FOR_OUTDOOR,
    )
    hourly = [
        HourlyWeather(
            time=now + timedelta(hours=i), temperature_c=20, precipitation_probability=0,
            weather_code=0, condition=condition, is_day=is_day,
        )
        for i in range(24)
    ]
    return WeatherReport(
        latitude=37.2, longitude=28.4, fetched_at=now, current=current, hourly=hourly,
        sunrise=now - timedelta(hours=3), sunset=now + timedelta(hours=3),
        minutes_until_sunset=minutes_until_sunset,
    )


@pytest.fixture
def fake_weather(monkeypatch):
    """Öneri endpoint'inin gerçek Open-Meteo yerine bizim verdiğimiz havayı kullanmasını sağlar.
    Kullanım: fake_weather(WeatherCondition.rain)"""

    def _set(condition=WeatherCondition.clear, **kwargs):
        report = make_weather(condition, **kwargs)
        monkeypatch.setattr("app.routers.recommendations.get_weather", lambda lat, lon: report)
        return report

    return _set


def register_user(client, email="ayse@example.com", password="gizli1234", role="seeker", name="Ayşe"):
    """Kullanıcı kaydeder; (token, Authorization header'ı) döndürür."""
    response = client.post(
        "/auth/register",
        json={"email": email, "password": password, "display_name": name, "role": role},
    )
    assert response.status_code == 201, response.json()
    token = response.json()["access_token"]
    return token, {"Authorization": f"Bearer {token}"}
