from decimal import Decimal

from sqlalchemy import Select, case, func, literal_column, select

from app.models import Card, Installment, PaymentAllocation, Purchase


def installment_rows(user_id: int) -> Select:
    """Una fila por cuota, con lo pagado, lo pendiente, su estado y lo que
    cuenta como 'utilizado' según la regla de cada tarjeta."""
    paid = (
        select(
            PaymentAllocation.installment_id.label("installment_id"),
            func.sum(PaymentAllocation.amount).label("paid"),
        )
        .group_by(PaymentAllocation.installment_id)
        .subquery()
    )

    paid_amount = func.coalesce(paid.c.paid, Decimal("0"))
    pending_amount = Installment.total - paid_amount

    status = case(
        (paid_amount == 0, literal_column("'pending'")),
        (paid_amount >= Installment.total, literal_column("'paid'")),
        else_=literal_column("'partial'"),
    )

    # Tarjeta con base 'principal' (tu IO): cuenta el capital pendiente.
    # Se asume que un pago cubre primero el interés y después el capital.
    utilized_amount = case(
        (Card.utilization_basis == "total", pending_amount),
        (pending_amount <= 0, pending_amount),
        else_=func.least(Installment.principal, pending_amount),
    )
    
    return (
        select(
            Installment.id.label("id"),
            Installment.purchase_id.label("purchase_id"),
            Purchase.description.label("description"),
            Purchase.installment_count.label("installment_count"),
            Card.id.label("card_id"),
            Card.name.label("card_name"),
            Installment.number.label("number"),
            Installment.principal.label("principal"),
            Installment.interest.label("interest"),
            Installment.total.label("total"),
            paid_amount.label("paid_amount"),
            pending_amount.label("pending_amount"),
            status.label("status"),
            utilized_amount.label("utilized_amount"),
            Installment.cutoff_date.label("cutoff_date"),
            Installment.billing_month.label("billing_month"),
            Installment.due_date.label("due_date"),
            Installment.adjusted_manually.label("adjusted_manually"),
        )
        .select_from(Installment)
        .join(Purchase, Purchase.id == Installment.purchase_id)
        .join(Card, Card.id == Purchase.card_id)
        .outerjoin(paid, paid.c.installment_id == Installment.id)
        .where(Card.user_id == user_id, Purchase.deleted_at.is_(None))
    )