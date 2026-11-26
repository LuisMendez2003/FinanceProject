from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Payment, PaymentAllocation
from app.queries import installment_rows


@dataclass
class Source:
    """Un pago del que se puede tomar dinero, con lo que le queda libre."""

    payment_id: int
    free: Decimal


def load_rows(db: Session, user_id: int, installment_ids: list[int]) -> dict[int, dict]:
    rows = installment_rows(user_id).subquery()
    found = db.execute(select(rows).where(rows.c.id.in_(installment_ids))).mappings().all()
    return {row["id"]: dict(row) for row in found}


def validate_requested(
    rows: dict[int, dict], requested: list[tuple[int, Decimal]], card_id: int
) -> None:
    seen: set[int] = set()
    for installment_id, amount in requested:
        if installment_id in seen:
            raise HTTPException(422, f"Installment {installment_id} appears twice")
        seen.add(installment_id)

        row = rows.get(installment_id)
        if row is None:
            raise HTTPException(404, f"Installment {installment_id} not found")
        if row["card_id"] != card_id:
            raise HTTPException(409, f"Installment {installment_id} belongs to another card")

        pending = row["pending_amount"]
        if pending == 0:
            raise HTTPException(409, f"Installment {installment_id} is already paid")
        if pending > 0 and not (0 < amount <= pending):
            raise HTTPException(
                422, f"Installment {installment_id}: amount must be between 0 and {pending}"
            )
        if pending < 0 and amount != pending:
            raise HTTPException(
                422, f"Installment {installment_id} is a credit: apply it in full ({pending})"
            )


def payment_free(db: Session, payment: Payment) -> Decimal:
    allocated = db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.amount), 0)).where(
            PaymentAllocation.payment_id == payment.id
        )
    )
    return payment.amount - allocated


def excess_sources(db: Session, card_id: int, exclude_payment_id: int) -> list[Source]:
    allocated = (
        select(
            PaymentAllocation.payment_id.label("payment_id"),
            func.sum(PaymentAllocation.amount).label("allocated"),
        )
        .group_by(PaymentAllocation.payment_id)
        .subquery()
    )
    free = Payment.amount - func.coalesce(allocated.c.allocated, 0)
    stmt = (
        select(Payment.id, free.label("free"))
        .outerjoin(allocated, allocated.c.payment_id == Payment.id)
        .where(Payment.card_id == card_id, Payment.id != exclude_payment_id, free > 0)
        .order_by(Payment.paid_on, Payment.id)
    )
    return [Source(payment_id=pid, free=amount) for pid, amount in db.execute(stmt)]


def apply_allocations(
    db: Session,
    payment: Payment,
    free_amount: Decimal,
    requested: list[tuple[int, Decimal]],
    use_excess: bool,
) -> None:
    """Reparte el dinero de `payment` (y, si se pide, el exceso de pagos
    anteriores de la misma tarjeta, el más antiguo primero) entre las cuotas."""
    credits = [(i, a) for i, a in requested if a < 0]
    charges = [(i, a) for i, a in requested if a > 0]

    # Un crédito (cashback) aplicado libera dinero del propio pago.
    sources = [Source(payment.id, free_amount - sum((a for _, a in credits), Decimal("0")))]
    if use_excess:
        sources += excess_sources(db, payment.card_id, payment.id)

    new_rows = [
        PaymentAllocation(payment_id=payment.id, installment_id=i, amount=a) for i, a in credits
    ]
    for installment_id, amount in charges:
        need = amount
        for source in sources:
            take = min(need, source.free)
            if take > 0:
                new_rows.append(
                    PaymentAllocation(
                        payment_id=source.payment_id, installment_id=installment_id, amount=take
                    )
                )
                source.free -= take
                need -= take
            if need == 0:
                break
        if need > 0:
            raise HTTPException(
                422,
                f"Not enough money to cover installment {installment_id}: {need} is missing",
            )
    db.add_all(new_rows)


def pay_in_full(
    db: Session, rows: list[dict], paid_on: date | None, note: str | None
) -> Payment:
    """Crea un pago por el neto pendiente de esas cuotas y lo asigna completo."""
    open_rows = [r for r in rows if r["pending_amount"] != 0]
    if not open_rows:
        raise HTTPException(409, "There is nothing pending in those installments")
    if len({r["card_id"] for r in open_rows}) > 1:
        raise HTTPException(409, "The installments belong to different cards")

    net = sum((r["pending_amount"] for r in open_rows), Decimal("0"))
    if net <= 0:
        raise HTTPException(409, "The net amount to pay is not positive")

    payment = Payment(
        card_id=open_rows[0]["card_id"], amount=net, paid_on=paid_on or date.today(), note=note
    )
    db.add(payment)
    db.flush()
    db.add_all(
        [
            PaymentAllocation(
                payment_id=payment.id, installment_id=r["id"], amount=r["pending_amount"]
            )
            for r in open_rows
        ]
    )
    return payment