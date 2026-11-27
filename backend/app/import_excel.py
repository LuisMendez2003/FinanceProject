import sys
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from openpyxl import load_workbook
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Card, Payment, PaymentAllocation, Purchase, User
from app.services.installments import money
from app.services.purchase_ops import make_plan, to_installments


def as_date(value) -> date:
    return value.date() if isinstance(value, datetime) else value


def dec(value) -> Decimal:
    return money(Decimal(str(value or 0)))


def table_rows(wb, sheet: str, table: str) -> list[dict]:
    ws = wb[sheet]
    tbl = ws.tables[table]
    rows = list(ws[tbl.ref])
    if tbl.totalsRowCount:
        rows = rows[: -tbl.totalsRowCount]
    headers = [str(c.value).strip() for c in rows[0]]
    return [
        dict(zip(headers, values))
        for values in ([c.value for c in row] for row in rows[1:])
        if any(v is not None for v in values)
    ]

def main(path: str, email: str) -> None:
    wb = load_workbook(path, data_only=True)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            sys.exit("User not found")
        if db.scalar(select(Card.id).where(Card.user_id == user.id)):
            sys.exit("This user already has cards; import only into an empty account")

        cards: dict[str, Card] = {}
        for row in table_rows(wb, "Tarjetas", "Tarjetas"):
            name = row["Tarjeta"]
            if not name or str(name).strip().lower() == "total":
                continue            
            limit = dec(row["Línea Crédito"])
            card = Card(
                user_id=user.id,
                name=name,
                credit_limit=limit,
                cutoff_day=int(row["Corte"]),
                payment_day=int(row["Fecha Pago"]),
                utilization_basis="principal" if name == "IO" else "total",
                status="active" if limit > 0 else "closed",
            )
            db.add(card)
            db.flush()
            cards[name] = card

        purchases: dict[int, Purchase] = {}
        for row in table_rows(wb, "Compras Crédito", "Compras"):
            card = cards[row["Tarjeta"]]
            amount = dec(row["Monto"])
            count = int(row["Cuotas"] or 1)
            tea = Decimal(str(row["TEA"] or 0))
            purchase_date = as_date(row["Fecha"])
            purchase = Purchase(
                card_id=card.id,
                purchase_date=purchase_date,
                category=row["Categoría"],
                description=row["Descripción"],
                amount=amount,
                installment_count=count,
                tea=tea,
                entry_type="cashback" if amount < 0 else "purchase",
            )
            purchase.installments = to_installments(
                make_plan(purchase_date, amount, count, tea, card)
            )
            db.add(purchase)
            db.flush()
            purchases[row["IDCompra"]] = purchase

        paid_groups = defaultdict(list)
        adjusted = 0
        for row in table_rows(wb, "Cuotas Crédito", "Cuotas"):
            purchase = purchases.get(row["IDCompra"])
            if purchase is None:
                continue
            installment = next(
                (i for i in purchase.installments if i.number == int(row["N° Cuota"])), None
            )
            if installment is None:
                continue
            principal, interest = dec(row["Capital"]), dec(row["Interés"])
            if (principal, interest) != (installment.principal, installment.interest):
                installment.principal = principal
                installment.interest = interest
                installment.adjusted_manually = True
                adjusted += 1
            if row["Pagado"] in (1, True):
                paid_groups[(purchase.card_id, as_date(row["MesPago"]))].append(installment)

        payments = 0
        for (card_id, month), installments in paid_groups.items():
            net = sum((i.principal + i.interest for i in installments), Decimal("0"))
            if net <= 0:
                print(f"Skipped payment (card {card_id}, {month}): net {net}")
                continue
            payment = Payment(card_id=card_id, amount=net, paid_on=month, note="Imported from Excel")
            db.add(payment)
            db.flush()
            db.add_all(
                PaymentAllocation(
                    payment_id=payment.id, installment_id=i.id, amount=i.principal + i.interest
                )
                for i in installments
            )
            payments += 1

        db.commit()
        print(
            f"Imported {len(cards)} cards, {len(purchases)} purchases, "
            f"{adjusted} adjusted installments, {payments} payments"
        )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])