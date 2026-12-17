from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (tabloların tanınması için import ediliyor)
from app.database import create_db_and_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()  # uygulama açılırken tabloları oluştur
    yield


app = FastAPI(title="NeYapsam API", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}
