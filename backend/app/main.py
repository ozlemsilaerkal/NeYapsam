from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import models  # noqa: F401  (tabloların tanınması için import ediliyor)
from app.database import create_db_and_tables
from app.auth import jwt_secret
from app.routers import auth, events, places, recommendations, weather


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
