from conftest import ok

from app.config import settings


def body(email, password="correct-horse-battery"):
    return {"email": email, "password": password}


def test_registration_status_is_public(client, monkeypatch):
    monkeypatch.setattr(settings, "allow_registration", True)
    assert ok(client.get("/auth/registration")) == {"enabled": True}
    monkeypatch.setattr(settings, "allow_registration", False)
    assert ok(client.get("/auth/registration")) == {"enabled": False}


def test_register_then_login(client):
    created = ok(client.post("/auth/register", json=body("Nuevo@Test.dev")), (201,))
    assert created["email"] == "nuevo@test.dev"
    token = ok(client.post("/auth/login", data={"username": "nuevo@test.dev",
                                                 "password": "correct-horse-battery"}))
    me = ok(client.get("/auth/me", headers={"Authorization": f"Bearer {token['access_token']}"}))
    assert me["email"] == "nuevo@test.dev"


def test_register_disabled_returns_403(client, monkeypatch):
    monkeypatch.setattr(settings, "allow_registration", False)
    assert client.post("/auth/register", json=body("x@test.dev")).status_code == 403


def test_duplicate_email_returns_409(client):
    ok(client.post("/auth/register", json=body("dup@test.dev")), (201,))
    assert client.post("/auth/register", json=body("DUP@test.dev")).status_code == 409


def test_short_password_is_rejected(client):
    assert client.post("/auth/register", json=body("corta@test.dev", "123")).status_code == 422


def test_registration_is_rate_limited_per_ip(client):
    for i in range(5):
        ok(client.post("/auth/register", json=body(f"u{i}@test.dev")), (201,))
    blocked = client.post("/auth/register", json=body("u5@test.dev"))
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
