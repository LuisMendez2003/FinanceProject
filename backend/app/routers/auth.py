from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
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


class RegisterIn(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+$", max_length=254)
    password: str = Field(min_length=10, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.get("/registration")
def registration_status():
    """Público: le dice al frontend si debe mostrar la pantalla de registro."""
    return {"enabled": settings.allow_registration}


@router.post("/register", status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if not settings.allow_registration:
        raise HTTPException(status_code=403, detail="Registration is disabled")
    # Máximo 5 registros por IP cada 15 minutos, para que nadie llene la base de cuentas.
    ip_key = f"register-ip:{request.client.host if request.client else 'unknown'}"
    wait = seconds_until_allowed(ip_key)
    if wait:
        raise HTTPException(
            status_code=429,
            detail=f"Demasiados intentos. Intenta de nuevo en {wait // 60 + 1} minutos.",
            headers={"Retry-After": str(wait)},
        )
    record_failure(ip_key)
    user = User(email=data.email.lower(), password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That email is already registered")
    return {"id": user.id, "email": user.email}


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