from datetime import date
from decimal import Decimal

from app.services.installments import build_plan, first_cutoff_date


def test_purchase_before_cutoff_day_enters_this_month():
    assert first_cutoff_date(date(2026, 10, 24), 25) == date(2026, 10, 25)


def test_purchase_on_cutoff_day_goes_to_next_month():
    assert first_cutoff_date(date(2026, 10, 25), 25) == date(2026, 11, 25)


def test_year_rollover():
    assert first_cutoff_date(date(2026, 12, 28), 25) == date(2027, 1, 25)


def test_xiaomi_plan_matches_excel():
    plan = build_plan(date(2026, 10, 28), Decimal("321.80"), 6, Decimal("0"), 25, 22)

    assert [p.principal for p in plan] == [Decimal("53.63")] * 5 + [Decimal("53.65")]
    assert sum(p.total for p in plan) == Decimal("321.80")
    assert plan[0].cutoff_date == date(2026, 11, 25)
    assert plan[5].cutoff_date == date(2027, 4, 25)
    assert plan[0].billing_month == date(2026, 11, 28)
    assert plan[0].due_date == date(2026, 12, 22)
    assert plan[5].due_date == date(2027, 5, 22)


def test_io_uses_its_own_payment_day():
    plan = build_plan(date(2026, 11, 26), Decimal("100.00"), 1, Decimal("0"), 25, 12)

    assert plan[0].cutoff_date == date(2026, 12, 25)
    assert plan[0].due_date == date(2027, 1, 12)


def test_french_method_principal_adds_up_to_amount():
    plan = build_plan(date(2026, 11, 1), Decimal("1000.00"), 12, Decimal("0.30"), 25, 22)

    assert sum(p.principal for p in plan) == Decimal("1000.00")
    assert all(p.interest > 0 for p in plan)