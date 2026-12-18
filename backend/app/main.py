from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (tabloların tanınması için import ediliyor)
from app.config import UPLOAD_DIR
from app.database import create_db_and_tables
from app.images import ensure_dirs
from app.auth import jwt_secret
from app.routers import admin, auth, events, likes, organizer, places, recommendations, weather


@asynccontextmanager
async def lifespan(app: FastAPI):
    jwt_secret()  # JWT_SECRET eksikse sunucu hiç açılmasın (güvensiz çalışmaktansa durmak iyidir)
    create_db_and_tables()  # uygulama açılırken tabloları oluştur
    yield


app = FastAPI(title="NeYapsam API", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(places.router)
app.include_router(events.router)
app.include_router(weather.router)
app.include_router(recommendations.router)
app.include_router(likes.router)
app.include_router(organizer.router)
app.include_router(admin.router)
app.include_router(admin.places_router)

# Yüklenen fotoğraflar /uploads/... adresinden sunulur (sadece bu klasör; kod ya da .env asla)
ensure_dirs()
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Pydantic'in uzun hata çıktısını sade bir listeye çevirir:
    {"detail": "...", "errors": [{"field": "latitude", "message": "..."}]}"""
    errors = []
    for err in exc.errors():
        # loc örn. ("body", "latitude") ya da ("query", "limit"); "body" kısmı gereksiz
        location = [str(part) for part in err["loc"] if part != "body"]
        message = err["msg"].removeprefix("Value error, ")
        errors.append({"field": ".".join(location) or "body", "message": message})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": "Gönderilen veri geçersiz", "errors": errors},
    )


@app.get("/health")
def health():
    return {"status": "ok"}
