import calendar
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
BILLING_DAY = 28  # tu "MesPago": pagas todo el día 28


@dataclass(frozen=True)
class InstallmentPlan:
    number: int
    principal: Decimal
    interest: Decimal
    cutoff_date: date
    billing_month: date
    due_date: date

    @property
    def total(self) -> Decimal:
        return self.principal + self.interest


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _add_months(year: int, month: int, months: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + months
    return index // 12, index % 12 + 1


def _clamp_day(year: int, month: int, day: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, last_day))


def first_cutoff_date(purchase_date: date, cutoff_day: int) -> date:
    """Primer corte que factura la compra: si compras antes del día de corte
    entra en el corte de este mes; el día de corte o después, en el siguiente."""
    this_cutoff = _clamp_day(purchase_date.year, purchase_date.month, cutoff_day)
    if purchase_date < this_cutoff:
        return this_cutoff
    year, month = _add_months(purchase_date.year, purchase_date.month, 1)
    return _clamp_day(year, month, cutoff_day)


def split_amount(
    amount: Decimal, count: int, tea: Decimal
) -> list[tuple[Decimal, Decimal]]:
    """Devuelve (capital, interés) por cuota. Sin TEA: reparto simple, y la
    última cuota absorbe los centavos. Con TEA: método francés."""
    if tea == 0:
        base = money(amount / count)
        principals = [base] * (count - 1)
        principals.append(amount - base * (count - 1))
        return [(p, Decimal("0.00")) for p in principals]

    monthly = (1 + tea) ** (Decimal(1) / 12) - 1
    payment = money(amount * monthly / (1 - (1 + monthly) ** -count))
    balance = amount
    result = []
    for k in range(1, count + 1):
        interest = money(balance * monthly)
        principal = balance if k == count else payment - interest
        result.append((principal, interest))
        balance -= principal
    return result


def build_plan(
    purchase_date: date,
    amount: Decimal,
    count: int,
    tea: Decimal,
    cutoff_day: int,
    payment_day: int,
) -> list[InstallmentPlan]:
    first_cutoff = first_cutoff_date(purchase_date, cutoff_day)
    amounts = split_amount(amount, count, tea)
    plan = []
    for number, (principal, interest) in enumerate(amounts, start=1):
        year, month = _add_months(first_cutoff.year, first_cutoff.month, number - 1)
        cutoff = _clamp_day(year, month, cutoff_day)
        due_year, due_month = _add_months(cutoff.year, cutoff.month, 1)
        plan.append(
            InstallmentPlan(
                number=number,
                principal=principal,
                interest=interest,
                cutoff_date=cutoff,
                billing_month=date(cutoff.year, cutoff.month, BILLING_DAY),
                due_date=_clamp_day(due_year, due_month, payment_day),
            )
        )
    return plan