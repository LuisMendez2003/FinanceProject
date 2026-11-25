from datetime import date
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Card, Installment, PaymentAllocation
from app.services.installments import InstallmentPlan, build_plan


def resolve_tea(
    entry_type: str, tea_input: Decimal | None, installment_count: int, card: Card
) -> Decimal:
    """TEA efectiva: un cashback o una compra directa sin TEA explícita no
    llevan interés; si no se indica, se usa la TEA por defecto de la tarjeta."""
    if entry_type == "cashback" or (tea_input is None and installment_count == 1):
        return Decimal("0")
    if tea_input is None:
        return card.default_tea
    return tea_input


def make_plan(
    purchase_date: date, amount: Decimal, count: int, tea: Decimal, card: Card
) -> list[InstallmentPlan]:
    return build_plan(
        purchase_date=purchase_date,
        amount=amount,
        count=count,
        tea=tea,
        cutoff_day=card.cutoff_day,
        payment_day=card.payment_day,
    )


def to_installments(plan: list[InstallmentPlan]) -> list[Installment]:
    return [
        Installment(
            number=p.number,
            principal=p.principal,
            interest=p.interest,
            cutoff_date=p.cutoff_date,
            billing_month=p.billing_month,
            due_date=p.due_date,
        )
        for p in plan
    ]


def has_payments(db: Session, purchase_id: int) -> bool:
    count = db.scalar(
        select(func.count(PaymentAllocation.id))
        .select_from(PaymentAllocation)
        .join(Installment, Installment.id == PaymentAllocation.installment_id)
        .where(Installment.purchase_id == purchase_id)
    )
    return bool(count)


def release_payments(db: Session, purchase_id: int) -> None:
    """Quita las asignaciones de pagos a las cuotas de esta compra; ese dinero
    vuelve a ser exceso de cada pago."""
    db.execute(
        delete(PaymentAllocation).where(
            PaymentAllocation.installment_id.in_(
                select(Installment.id).where(Installment.purchase_id == purchase_id)
            )
        )
    )


def has_manual_adjustments(db: Session, purchase_id: int) -> bool:
    count = db.scalar(
        select(func.count(Installment.id)).where(
            Installment.purchase_id == purchase_id,
            Installment.adjusted_manually.is_(True),
        )
    )
    return bool(count)