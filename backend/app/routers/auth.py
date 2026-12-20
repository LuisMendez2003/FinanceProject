import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import get_current_user_id
from app.models import User
from app.ratelimit import record_failure, reset, seconds_until_allowed
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=128)


class GoogleIn(BaseModel):
    credential: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.get("/registration")
def registration_status():
    """Público: le dice al frontend si debe mostrar la pantalla de registro."""
    return {"enabled": settings.allow_registration}

@router.post("/login", response_model=TokenOut)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form.username.lower()
    email_key = f"email:{email}"
    ip_key = f"ip:{request.client.host if request.client else 'unknown'}"

    wait = max(seconds_until_allowed(email_key), seconds_until_allowed(ip_key))
    if wait:
        raise HTTPException(
            status_code=429,
            detail=f"Demasiados intentos. Intenta de nuevo en {wait // 60 + 1} minutos.",
            headers={"Retry-After": str(wait)},
        )

    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(form.password, user.password_hash):
        record_failure(email_key)
        record_failure(ip_key)
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    reset(email_key)
    return TokenOut(access_token=create_access_token(user.id, user.token_version))


@router.post("/google", response_model=TokenOut)
def google_login(data: GoogleIn, db: Session = Depends(get_db)):
    if not settings.google_client_id:
        raise HTTPException(status_code=503, detail="Google login no configurado")
    try:
        info = id_token.verify_oauth2_token(
            data.credential, google_requests.Request(), settings.google_client_id
        )
    except ValueError:
        raise HTTPException(status_code=401, detail="Token de Google inválido")
    if not info.get("email_verified"):
        raise HTTPException(status_code=403, detail="Tu correo de Google no está verificado")

    email = info["email"].lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        # Solo se crean cuentas nuevas por Google si el registro está abierto.
        if not settings.allow_registration:
            raise HTTPException(status_code=403, detail="Esta cuenta no está habilitada")
        # Contraseña aleatoria que nadie conoce: la cuenta entra solo por Google.
        user = User(email=email, password_hash=hash_password(secrets.token_urlsafe(32)))
        db.add(user)
        db.commit()
        db.refresh(user)
    return TokenOut(access_token=create_access_token(user.id, user.token_version))


@router.get("/me")
def me(db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    user = db.get(User, user_id)
    return {"id": user_id, "email": user.email if user else None}


@router.post("/change-password", response_model=TokenOut)
def change_password(
    data: ChangePasswordIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    user = db.get(User, user_id)
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="La contraseña actual no es correcta")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1  # invalida las sesiones de los demás dispositivos
    db.commit()
    return TokenOut(access_token=create_access_token(user.id, user.token_version))


@router.post("/logout-all", status_code=204)
def logout_all(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    user = db.get(User, user_id)
    user.token_version += 1
    db.commit()