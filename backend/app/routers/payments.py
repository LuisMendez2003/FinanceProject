from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user_id
from app.models import Card, Payment, PaymentAllocation
from app.queries import installment_rows
from app.schemas import (
    AllocateRequest,
    AllocationOut,
    PayInstallments,
    PaymentCreate,
    PaymentOut,
    PayMonth,
)
from app.services.payment_ops import (
    apply_allocations,
    load_rows,
    pay_in_full,
    payment_free,
    validate_requested,
)

router = APIRouter(prefix="/payments", tags=["payments"])


def payment_out(db: Session, payment: Payment) -> PaymentOut:
    allocations = db.scalars(
        select(PaymentAllocation)
        .where(PaymentAllocation.payment_id == payment.id)
        .order_by(PaymentAllocation.id)
    ).all()
    allocated = sum((a.amount for a in allocations), Decimal("0"))
    return PaymentOut(
        id=payment.id,
        card_id=payment.card_id,
        amount=payment.amount,
        paid_on=payment.paid_on,
        note=payment.note,
        allocated=allocated,
        excess=payment.amount - allocated,
        allocations=[AllocationOut.model_validate(a) for a in allocations],
    )


def get_owned_card(db: Session, card_id: int, user_id: int) -> Card:
    card = db.scalar(select(Card).where(Card.id == card_id, Card.user_id == user_id))
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    return card


def get_owned_payment(db: Session, payment_id: int, user_id: int) -> Payment:
    payment = db.scalar(
        select(Payment)
        .join(Card, Card.id == Payment.card_id)
        .where(Payment.id == payment_id, Card.user_id == user_id)
    )
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


@router.post("", response_model=PaymentOut, status_code=201)
def create_payment(
    data: PaymentCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    card = get_owned_card(db, data.card_id, user_id)
    requested = [(a.installment_id, a.amount) for a in data.allocations]
    rows = load_rows(db, user_id, [i for i, _ in requested])
    validate_requested(rows, requested, card.id)

    payment = Payment(
        card_id=card.id, amount=data.amount, paid_on=data.paid_on, note=data.note
    )
    db.add(payment)
    db.flush()
    apply_allocations(db, payment, data.amount, requested, data.use_excess)
    db.commit()
    db.refresh(payment)
    return payment_out(db, payment)


@router.post("/pay-installments", response_model=PaymentOut, status_code=201)
def pay_installments(
    data: PayInstallments,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    rows = load_rows(db, user_id, data.installment_ids)
    missing = set(data.installment_ids) - rows.keys()
    if missing:
        raise HTTPException(status_code=404, detail=f"Installments not found: {sorted(missing)}")
    payment = pay_in_full(db, list(rows.values()), data.paid_on, data.note)
    db.commit()
    db.refresh(payment)
    return payment_out(db, payment)


@router.post("/pay-month", response_model=PaymentOut, status_code=201)
def pay_month(
    data: PayMonth,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    card = get_owned_card(db, data.card_id, user_id)
    rows = installment_rows(user_id).subquery()
    found = (
        db.execute(
            select(rows).where(
                rows.c.card_id == card.id,
                rows.c.billing_month == data.billing_month,
                rows.c.status != "paid",
            )
        )
        .mappings()
        .all()
    )
    payment = pay_in_full(db, [dict(r) for r in found], data.paid_on, data.note)
    db.commit()
    db.refresh(payment)
    return payment_out(db, payment)


@router.get("", response_model=list[PaymentOut])
def list_payments(
    card_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    stmt = (
        select(Payment)
        .join(Card, Card.id == Payment.card_id)
        .where(Card.user_id == user_id)
        .order_by(Payment.paid_on.desc(), Payment.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if card_id is not None:
        stmt = stmt.where(Payment.card_id == card_id)
    return [payment_out(db, p) for p in db.scalars(stmt).all()]


@router.get("/{payment_id}", response_model=PaymentOut)
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    return payment_out(db, get_owned_payment(db, payment_id, user_id))


@router.post("/{payment_id}/allocations", response_model=PaymentOut)
def allocate_payment(
    payment_id: int,
    data: AllocateRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    payment = get_owned_payment(db, payment_id, user_id)
    requested = [(a.installment_id, a.amount) for a in data.allocations]
    rows = load_rows(db, user_id, [i for i, _ in requested])
    validate_requested(rows, requested, payment.card_id)
    apply_allocations(db, payment, payment_free(db, payment), requested, data.use_excess)
    db.commit()
    db.refresh(payment)
    return payment_out(db, payment)


@router.delete("/{payment_id}/allocations/{allocation_id}", status_code=204)
def remove_allocation(
    payment_id: int,
    allocation_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    payment = get_owned_payment(db, payment_id, user_id)
    allocation = db.scalar(
        select(PaymentAllocation).where(
            PaymentAllocation.id == allocation_id,
            PaymentAllocation.payment_id == payment.id,
        )
    )
    if allocation is None:
        raise HTTPException(status_code=404, detail="Allocation not found")
    db.delete(allocation)
    db.commit()


@router.delete("/{payment_id}", status_code=204)
def delete_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    payment = get_owned_payment(db, payment_id, user_id)
    db.execute(delete(PaymentAllocation).where(PaymentAllocation.payment_id == payment.id))
    db.delete(payment)
    db.commit()