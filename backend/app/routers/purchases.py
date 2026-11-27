from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from datetime import date
from typing import Literal

from app.db import get_db
from app.deps import get_current_user_id
from app.models import Card, Installment, Purchase
from app.schemas import PurchaseCreate, PurchaseOut, PurchaseUpdate, PurchaseBulkCreate
from app.services.purchase_ops import (
    has_manual_adjustments,
    has_payments,
    make_plan,
    release_payments,
    resolve_tea,
    to_installments,
)

router = APIRouter(prefix="/purchases", tags=["purchases"])

FINANCIAL_FIELDS = {"card_id", "purchase_date", "amount", "installment_count", "tea"}


def get_owned_purchase(db: Session, purchase_id: int, user_id: int) -> Purchase:
    purchase = db.scalar(
        select(Purchase)
        .join(Card, Card.id == Purchase.card_id)
        .where(Purchase.id == purchase_id, Card.user_id == user_id)
    )
    if purchase is None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    return purchase


def get_active_card(db: Session, card_id: int, user_id: int) -> Card:
    card = db.scalar(select(Card).where(Card.id == card_id, Card.user_id == user_id))
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    if card.status != "active":
        raise HTTPException(status_code=409, detail="Card is closed")
    return card


def build_purchase(
    db: Session, user_id: int, data: PurchaseCreate, cards: dict[int, Card]
) -> Purchase:
    card = cards.get(data.card_id)
    if card is None:
        card = get_active_card(db, data.card_id, user_id)
        cards[card.id] = card
    tea = resolve_tea(data.entry_type, data.tea, data.installment_count, card)
    plan = make_plan(data.purchase_date, data.amount, data.installment_count, tea, card)
    purchase = Purchase(
        card_id=card.id,
        purchase_date=data.purchase_date,
        category=data.category,
        description=data.description,
        amount=data.amount,
        installment_count=data.installment_count,
        tea=tea,
        entry_type=data.entry_type,
    )
    purchase.installments = to_installments(plan)
    return purchase


@router.post("", response_model=PurchaseOut, status_code=201)
def create_purchase(
    data: PurchaseCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    purchase = build_purchase(db, user_id, data, {})
    db.add(purchase)
    db.commit()
    db.refresh(purchase)
    return purchase


@router.post("/bulk", response_model=list[PurchaseOut], status_code=201)
def create_purchases_bulk(
    data: PurchaseBulkCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    """Hasta 200 compras en una sola transacción: o se guardan todas o ninguna."""
    cards: dict[int, Card] = {}
    purchases = []
    for index, item in enumerate(data.items, start=1):
        try:
            purchases.append(build_purchase(db, user_id, item, cards))
        except HTTPException as error:
            raise HTTPException(error.status_code, f"Item {index}: {error.detail}")
    db.add_all(purchases)
    db.commit()
    for purchase in purchases:
        db.refresh(purchase)
    return purchases


@router.get("", response_model=list[PurchaseOut])
@router.get("", response_model=list[PurchaseOut])
def list_purchases(
    card_id: int | None = None,
    category: str | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Literal["date_desc", "date_asc", "amount_desc", "amount_asc"] = "date_desc",
    include_deleted: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    orders = {
        "date_desc": (Purchase.purchase_date.desc(), Purchase.id.desc()),
        "date_asc": (Purchase.purchase_date.asc(), Purchase.id.asc()),
        "amount_desc": (Purchase.amount.desc(), Purchase.id.desc()),
        "amount_asc": (Purchase.amount.asc(), Purchase.id.asc()),
    }
    stmt = (
        select(Purchase)
        .join(Card, Card.id == Purchase.card_id)
        .where(Card.user_id == user_id)
        .options(selectinload(Purchase.installments))
        .order_by(*orders[sort])
        .limit(limit)
        .offset(offset)
    )
    if card_id is not None:
        stmt = stmt.where(Purchase.card_id == card_id)
    if category:
        stmt = stmt.where(func.lower(Purchase.category) == category.lower())
    if q and q.strip():
        stmt = stmt.where(Purchase.description.icontains(q.strip(), autoescape=True))
    if date_from is not None:
        stmt = stmt.where(Purchase.purchase_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Purchase.purchase_date <= date_to)
    if not include_deleted:
        stmt = stmt.where(Purchase.deleted_at.is_(None))
    return db.scalars(stmt).all()


@router.get("/categories", response_model=list[str])
def list_categories(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    return db.scalars(
        select(Purchase.category)
        .join(Card, Card.id == Purchase.card_id)
        .where(Card.user_id == user_id, Purchase.deleted_at.is_(None))
        .group_by(Purchase.category)
        .order_by(func.lower(Purchase.category))
    ).all()

@router.get("/{purchase_id}", response_model=PurchaseOut)
def get_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    purchase = db.scalar(
        select(Purchase)
        .join(Card, Card.id == Purchase.card_id)
        .where(Purchase.id == purchase_id, Card.user_id == user_id)
        .options(selectinload(Purchase.installments))
    )
    if purchase is None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    return purchase


@router.patch("/{purchase_id}", response_model=PurchaseOut)
def update_purchase(
    purchase_id: int,
    data: PurchaseUpdate,
    force: bool = False,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    purchase = get_owned_purchase(db, purchase_id, user_id)
    if purchase.deleted_at is not None:
        raise HTTPException(status_code=409, detail="Purchase is annulled; restore it first")

    changes = data.model_dump(exclude_unset=True)
    tea_given = "tea" in changes
    changes = {k: v for k, v in changes.items() if v is not None or k == "tea"}
    if not changes:
        raise HTTPException(status_code=422, detail="Nothing to update")

    regenerate = bool(FINANCIAL_FIELDS & changes.keys())

    if regenerate:
        if has_payments(db, purchase.id):
            raise HTTPException(
                status_code=409,
                detail="This purchase has payments applied. Undo them before changing "
                "amount, date, installments, TEA or card.",
            )
        if not force and has_manual_adjustments(db, purchase.id):
            raise HTTPException(
                status_code=409,
                detail="Some installments were adjusted manually and would be "
                "regenerated. Use force=true to overwrite them.",
            )

        card = (
            get_active_card(db, changes["card_id"], user_id)
            if "card_id" in changes
            else db.get(Card, purchase.card_id)
        )
        amount = changes.get("amount", purchase.amount)
        count = changes.get("installment_count", purchase.installment_count)
        purchase_date = changes.get("purchase_date", purchase.purchase_date)

        if purchase.entry_type == "purchase" and amount <= 0:
            raise HTTPException(status_code=422, detail="amount must be positive")
        if purchase.entry_type == "cashback" and (amount >= 0 or count != 1):
            raise HTTPException(
                status_code=422,
                detail="a cashback needs a negative amount and a single installment",
            )

        if tea_given:
            tea_input = changes["tea"]
        elif purchase.tea > 0 and count > 1:
            tea_input = purchase.tea
        else:
            tea_input = None
        tea = resolve_tea(purchase.entry_type, tea_input, count, card)

        plan = make_plan(purchase_date, amount, count, tea, card)

        db.execute(delete(Installment).where(Installment.purchase_id == purchase.id))
        purchase.card_id = card.id
        purchase.purchase_date = purchase_date
        purchase.amount = amount
        purchase.installment_count = count
        purchase.tea = tea
        new_installments = to_installments(plan)
        for installment in new_installments:
            installment.purchase_id = purchase.id
        db.add_all(new_installments)

    for field in ("category", "description"):
        if field in changes:
            setattr(purchase, field, changes[field])

    db.commit()
    db.refresh(purchase)
    return purchase


@router.delete("/{purchase_id}", status_code=204)
def annul_purchase(
    purchase_id: int,
    force: bool = False,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    purchase = get_owned_purchase(db, purchase_id, user_id)
    if purchase.deleted_at is not None:
        raise HTTPException(status_code=409, detail="Purchase is already annulled")

    if has_payments(db, purchase.id):
        if not force:
            raise HTTPException(
                status_code=409,
                detail="This purchase has payments applied to its installments. "
                "Use force=true to release them (that money becomes excess) and annul it.",
            )
        release_payments(db, purchase.id)

    purchase.deleted_at = func.now()
    db.commit()


@router.post("/{purchase_id}/restore", response_model=PurchaseOut)
def restore_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    purchase = get_owned_purchase(db, purchase_id, user_id)
    if purchase.deleted_at is None:
        raise HTTPException(status_code=409, detail="Purchase is not annulled")
    purchase.deleted_at = None
    db.commit()
    db.refresh(purchase)
    return purchase