from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.services.weather import WeatherReport, WeatherUnavailable, get_weather

router = APIRouter(prefix="/weather", tags=["Hava durumu"])


@router.get("", response_model=WeatherReport, summary="Konumun hava durumu ve gün batımı")
def weather(
    lat: Annotated[float, Query(ge=-90, le=90, description="Enlem")],
    lon: Annotated[float, Query(ge=-180, le=180, description="Boylam")],
):
    try:
        return get_weather(lat, lon)
    except WeatherUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Hava durumu servisine şu an ulaşılamıyor, biraz sonra tekrar dene.",
        )
