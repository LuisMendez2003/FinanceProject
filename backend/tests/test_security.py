import jwt
import pytest
from conftest import ok
from sqlalchemy import text

from app.db import engine

READ_ENDPOINTS = [
    "/auth/me", "/cards", "/purchases", "/purchases/categories", "/installments",
    "/payments", "/reports/cards", "/reports/pending", "/income?year=2026",
    "/fixed-expenses", "/fixed-expenses/summary", "/export/excel", "/export/csv/compras",
]

SNAPSHOT_PATHS = [
    "/cards", "/purchases?include_deleted=true", "/installments", "/payments",
    "/reports/cards", "/reports/pending", "/income?year=2026",
    "/fixed-expenses?include_inactive=true", "/fixed-expenses/summary?month=2026-11-01",
]


def snapshot(client, headers):
    return {path: client.get(path, headers=headers).json() for path in SNAPSHOT_PATHS}


def purchase_body(card_id):
    return {"card_id": card_id, "purchase_date": "2026-11-20", "category": "Hack",
            "description": "Compra ajena", "amount": "10.00", "installment_count": 1}


@pytest.mark.parametrize("path", READ_ENDPOINTS)
def test_endpoints_require_login(client, path):
    assert client.get(path).status_code == 401


def test_other_user_sees_nothing(client, alice_data, bob):
    empty = [
        "/cards", "/purchases?include_deleted=true", "/purchases/categories", "/installments",
        "/payments", "/income?year=2026", "/fixed-expenses?include_inactive=true", "/reports/cards",
    ]
    for path in empty:
        assert client.get(path, headers=bob).json() == [], path
    assert client.get("/reports/pending", headers=bob).json()["months"] == []
    assert client.get("/fixed-expenses/summary?month=2026-11-01", headers=bob).json()["items"] == []
    for table in ["tarjetas", "compras", "cuotas", "pagos", "asignaciones", "ingresos","gastos_fijos","registros_fijos"]:
        lines = client.get(f"/export/csv/{table}", headers=bob).text.strip().splitlines()
        assert len(lines) == 1, f"export {table} filtra datos ajenos"


def test_other_user_cannot_touch_my_resources(client, alice, bob, alice_data):
    d = alice_data
    before = snapshot(client, alice)
    attacks = [
        ("PATCH", f"/cards/{d['card']}", {"name": "hacked"}),
        ("GET", f"/purchases/{d['purchase']}", None),
        ("PATCH", f"/purchases/{d['purchase']}", {"description": "hacked"}),
        ("DELETE", f"/purchases/{d['purchase']}?force=true", None),
        ("POST", f"/purchases/{d['purchase']}/restore", None),
        ("PATCH", f"/installments/{d['installment']}", {"principal": "1.00"}),
        ("GET", f"/payments/{d['payment']}", None),
        ("POST", f"/payments/{d['payment']}/allocations",
         {"allocations": [{"installment_id": d["installment"], "amount": "1.00"}]}),
        ("DELETE", f"/payments/{d['payment']}/allocations/{d['allocation']}", None),
        ("DELETE", f"/payments/{d['payment']}", None),
        ("PATCH", f"/income/{d['income']}", {"bonus": "1.00"}),
        ("PATCH", f"/fixed-expenses/{d['fixed']}", {"name": "hacked"}),
        ("DELETE", f"/fixed-expenses/{d['fixed']}", None),
        ("PUT", f"/fixed-expenses/{d['fixed']}/records", {"month": "2026-11-01", "amount": "1.00"}),
    ]
    for method, url, body in attacks:
        response = client.request(method, url, json=body, headers=bob)
        assert response.status_code == 404, f"{method} {url} -> {response.status_code}"
    assert snapshot(client, alice) == before


def test_other_user_cannot_link_to_my_data(client, alice, bob, alice_data):
    d = alice_data
    before = snapshot(client, alice)
    bob_card = ok(client.post(
        "/cards",
        json={"name": "Bob", "credit_limit": "500.00", "cutoff_day": 20, "payment_day": 15},
        headers=bob,
    ))["id"]
    bob_purchase = ok(client.post("/purchases", json=purchase_body(bob_card), headers=bob))["id"]

    attacks = [
        ("POST", "/purchases", purchase_body(d["card"])),
        ("POST", "/purchases/bulk", {"items": [purchase_body(bob_card), purchase_body(d["card"])]}),
        ("PATCH", f"/purchases/{bob_purchase}", {"card_id": d["card"]}),
        ("POST", "/payments", {"card_id": d["card"], "amount": "10.00", "paid_on": "2026-11-26"}),
        ("POST", "/payments",
         {"card_id": bob_card, "amount": "10.00", "paid_on": "2026-11-26",
          "allocations": [{"installment_id": d["installment"], "amount": "5.00"}]}),
        ("POST", "/payments/pay-installments", {"installment_ids": [d["installment"]]}),
        ("POST", "/payments/pay-month", {"card_id": d["card"], "billing_month": "2026-11-28"}),
    ]
    for method, url, body in attacks:
        response = client.request(method, url, json=body, headers=bob)
        assert response.status_code == 404, f"{method} {url} -> {response.status_code}"

    assert snapshot(client, alice) == before
    # El lote rechazado no dejó compras sueltas a medias en la cuenta de Bob.
    assert len(client.get("/purchases", headers=bob).json()) == 1


def test_change_password_revokes_old_sessions(client, alice, password):
    new = ok(client.post(
        "/auth/change-password",
        json={"current_password": password, "new_password": "another-long-password"},
        headers=alice,
    ))
    assert client.get("/auth/me", headers=alice).status_code == 401
    fresh = {"Authorization": f"Bearer {new['access_token']}"}
    assert client.get("/auth/me", headers=fresh).status_code == 200


def test_logout_all_revokes_sessions(client, alice):
    assert client.post("/auth/logout-all", headers=alice).status_code == 204
    assert client.get("/auth/me", headers=alice).status_code == 401


def test_forged_token_is_rejected(client, alice):
    forged = jwt.encode({"sub": "1", "ver": 0}, "not-the-real-secret", algorithm="HS256")
    assert client.get("/cards", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_token_of_deleted_user_is_rejected(client, alice):
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))
    assert client.get("/auth/me", headers=alice).status_code == 401


def test_login_is_blocked_after_repeated_failures(client, alice, password):
    for _ in range(5):
        wrong = client.post("/auth/login", data={"username": "alice@test.dev", "password": "wrong"})
        assert wrong.status_code == 401
    blocked = client.post("/auth/login", data={"username": "alice@test.dev", "password": password})
    assert blocked.status_code == 429

def test_excel_round_trip_between_accounts(client, alice, bob, alice_data):
    exported = client.get("/export/excel", headers=alice)
    assert exported.status_code == 200
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    files = {"file": ("backup.xlsx", exported.content, mime)}
    before = snapshot(client, alice)

    response = client.post("/import/excel", files=files, headers=bob)
    assert response.status_code == 201, response.text

    def totals(headers):
        cards = client.get("/reports/cards", headers=headers).json()
        pending = client.get("/reports/pending", headers=headers).json()
        income = client.get("/income?year=2026", headers=headers).json()
        payments = client.get("/payments", headers=headers).json()
        return (
            [{k: v for k, v in c.items() if k != "id"} for c in cards],
            [(m["billing_month"], m["total"]) for m in pending["months"]],
            [i["net"] for i in income],
            [(p["amount"], p["excess"]) for p in payments],
        )

    assert totals(bob) == totals(alice)
    assert snapshot(client, alice) == before  # importar no toca la cuenta de origen
    again = client.post("/import/excel", files=files, headers=bob)
    assert again.status_code == 409