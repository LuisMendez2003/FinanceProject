import os

import pytest
from dotenv import dotenv_values

_real_url = dotenv_values(".env").get("DATABASE_URL")
if not _real_url:
    raise RuntimeError("Ejecuta pytest desde la carpeta backend (no se encontró DATABASE_URL).")
os.environ["DATABASE_URL"] = f"{_real_url}_test"
os.environ.setdefault("JWT_SECRET", "x" * 48)
os.environ["ALLOW_REGISTRATION"] = "true"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import ratelimit  # noqa: E402
from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402

PASSWORD = "correct-horse-battery"

from app.db import SessionLocal  # agrega al bloque de imports de app
from app.models import User
from app.security import hash_password


def register(client: TestClient, email: str) -> dict:
    with SessionLocal() as db:
        db.add(User(email=email, password_hash=hash_password(PASSWORD)))
        db.commit()
    token = ok(client.post("/auth/login", data={"username": email, "password": PASSWORD}))
    return {"Authorization": f"Bearer {token['access_token']}"}


def ok(response, statuses=(200, 201)):
    assert response.status_code in statuses, response.text
    return response.json()

@pytest.fixture(scope="session", autouse=True)
def schema():
    assert engine.url.database.endswith("_test"), "Me niego a correr contra una base que no es de pruebas"
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def clean():
    ratelimit._failures.clear()
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def password():
    return PASSWORD


@pytest.fixture
def alice(client):
    return register(client, "alice@test.dev")


@pytest.fixture
def bob(client):
    return register(client, "bob@test.dev")


@pytest.fixture
def alice_data(client, alice):
    """Alice tiene una tarjeta, una compra en cuotas, un pago, ingresos y un gasto fijo."""
    card = ok(client.post(
        "/cards",
        json={"name": "Visa", "credit_limit": "2000.00", "cutoff_day": 25, "payment_day": 22},
        headers=alice,
    ))
    purchase = ok(client.post(
        "/purchases",
        json={"card_id": card["id"], "purchase_date": "2026-11-20", "category": "Comida",
              "description": "Manzanas", "amount": "400.00", "installment_count": 6},
        headers=alice,
    ))
    installment_id = purchase["installments"][0]["id"]
    payment = ok(client.post(
        "/payments",
        json={"card_id": card["id"], "amount": "150.00", "paid_on": "2026-11-26",
              "allocations": [{"installment_id": installment_id, "amount": "66.67"}]},
        headers=alice,
    ))
    income = ok(client.post(
        "/income/year",
        json={"year": 2026, "base_salary": "3200.00", "bonus": "70.00",
              "pension_rate": "0.1137", "health_deduction": "76.00"},
        headers=alice,
    ))
    fixed = ok(client.post(
        "/fixed-expenses",
        json={"name": "Netflix", "kind": "subscription", "estimated_amount": "10.90"},
        headers=alice,
    ))
    return {
        "card": card["id"],
        "purchase": purchase["id"],
        "installment": installment_id,
        "payment": payment["id"],
        "allocation": payment["allocations"][0]["id"],
        "income": income[0]["id"],
        "fixed": fixed["id"],
    }