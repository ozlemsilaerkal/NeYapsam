"""Coğrafi yardımcılar."""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """İki nokta arasındaki kuş uçuşu mesafe (km).

    Dünya'yı küre kabul eder. Düz bir haritadaki Pisagor hesabı yerine küre yüzeyindeki
    en kısa yayı (büyük çember) hesaplar:
        a = sin²(Δφ/2) + cos φ1 · cos φ2 · sin²(Δλ/2)
        d = 2R · arcsin(√a)
    φ = enlem, λ = boylam (radyan cinsinden), R = Dünya yarıçapı.
    """
    phi1, phi2 = radians(lat1), radians(lat2)
    d_phi = radians(lat2 - lat1)
    d_lambda = radians(lon2 - lon1)
    a = sin(d_phi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def bounding_box(lat: float, lon: float, radius_km: float) -> tuple[float, float, float, float]:
    """Bir noktanın çevresindeki kabaca kare alan: (min_lat, max_lat, min_lon, max_lon).

    Veritabanından önce bu kareye düşen kayıtları çekip, kesin mesafeyi sonra Haversine ile
    hesaplıyoruz. Böylece binlerce kaydın hepsi için trigonometri yapmak gerekmiyor.
    1 derece enlem ≈ 111 km; 1 derece boylam ≈ 111 km · cos(enlem) (kutuplara doğru daralır).
    """
    d_lat = radius_km / 111.0
    d_lon = radius_km / (111.0 * max(cos(radians(lat)), 0.01))
    return lat - d_lat, lat + d_lat, lon - d_lon, lon + d_lon
