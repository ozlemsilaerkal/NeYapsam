from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlmodel import Session, select

from app.auth import CurrentUser, create_access_token, hash_password, verify_password
from app.database import get_session
from app.images import delete_uploaded_image
from app.models import Event, User, UserPublic, UserRole
from app.ratelimit import login_limiter, register_limiter

router = APIRouter(prefix="/auth", tags=["Giriş"])

SessionDep = Annotated[Session, Depends(get_session)]

# Üst sınır: çok uzun bir "şifre" ile sunucuyu yormayı (Argon2 pahalıdır) engeller
PASSWORD_MIN, PASSWORD_MAX = 8, 128


def _normalize_email(email: str) -> str:
    return email.strip().lower()


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    display_name: str = Field(min_length=1, max_length=60)
    role: UserRole = UserRole.seeker

    @field_validator("display_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("İsim boş olamaz")
        return value

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if value.isdigit() or value.isalpha():
            raise ValueError("Şifre hem harf hem rakam içermeli")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


class PasswordConfirm(BaseModel):
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(user), user=UserPublic.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, summary="Kayıt ol")
def register(data: RegisterRequest, request: Request, session: SessionDep):
    ip = _client_ip(request)
    if register_limiter.is_blocked(ip):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Çok fazla kayıt denemesi, biraz sonra tekrar dene.")
    register_limiter.hit(ip)

    email = _normalize_email(data.email)
    if session.exec(select(User).where(User.email == email)).first() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu e-posta ile kayıtlı bir hesap var, giriş yapmayı dene.")

    user = User(
        email=email,
        password_hash=hash_password(data.password),
        display_name=data.display_name,
        role=data.role,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return _token_response(user)


@router.post("/login", response_model=TokenResponse, summary="Giriş yap")
def login(data: LoginRequest, request: Request, session: SessionDep):
    email = _normalize_email(data.email)
    key = f"{_client_ip(request)}|{email}"
    if login_limiter.is_blocked(key):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Çok fazla hatalı deneme. 15 dakika sonra tekrar dene.",
        )

    user = session.exec(select(User).where(User.email == email)).first()
    if not verify_password(data.password, user.password_hash if user else None):
        login_limiter.hit(key)
        # Hangisinin yanlış olduğunu söylemiyoruz: saldırgana "bu e-posta kayıtlı" bilgisi vermemek için
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-posta veya şifre hatalı.")

    login_limiter.reset(key)
    return _token_response(user)


@router.get("/me", response_model=UserPublic, summary="Giriş yapmış kullanıcı")
def me(user: CurrentUser):
    return user


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT, summary="Tüm cihazlardan çıkış")
def logout_all(user: CurrentUser, session: SessionDep):
    user.token_version += 1  # bu kullanıcının o ana kadarki bütün token'ları geçersiz olur
    session.add(user)
    session.commit()


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT, summary="Hesabımı sil")
def delete_account(data: PasswordConfirm, user: CurrentUser, session: SessionDep):
    # Token çalınmış olsa bile hesabın silinememesi için şifre tekrar istenir
    if not verify_password(data.password, user.password_hash):
        # 401 değil 403: oturum geçerli, sadece şifre yanlış (uygulama 401 görünce çıkış yaptırır)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Şifre hatalı.")
    # Etkinlik kayıtları ve beğeniler veritabanında otomatik silinir (ON DELETE CASCADE);
    # yüklenen fotoğraf dosyalarını ise diskten biz silmeliyiz
    for event in session.exec(select(Event).where(Event.organizer_id == user.id)).all():
        delete_uploaded_image(event.image_url)
    session.delete(user)
    session.commit()
