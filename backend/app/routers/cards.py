from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import Card
from app.schemas import CardCreate, CardOut

router = APIRouter(prefix="/cards", tags=["cards"])


@router.post("", response_model=CardOut, status_code=201)
def create_card(
    data: CardCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    card = Card(user_id=user_id, **data.model_dump())
    db.add(card)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="You already have a card with that name")
    db.refresh(card)
    return card


@router.get("", response_model=list[CardOut])
def list_cards(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    return db.scalars(select(Card).where(Card.user_id == user_id).order_by(Card.id)).all()