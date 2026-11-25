from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import Card
from app.schemas import CardCreate, CardOut, CardUpdate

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


@router.patch("/{card_id}", response_model=CardOut)
def update_card(
    card_id: int,
    data: CardUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    card = db.scalar(select(Card).where(Card.id == card_id, Card.user_id == user_id))
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    if not changes:
        raise HTTPException(status_code=422, detail="Nothing to update")
    for field, value in changes.items():
        setattr(card, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="You already have a card with that name")
    db.refresh(card)
    return card