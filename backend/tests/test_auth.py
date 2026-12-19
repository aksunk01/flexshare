from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_signup_login_me_and_csrf_enforcement():
    signup = client.post(
        "/auth/signup",
        json={"email": "newuser@example.com", "password": "correcthorse123", "full_name": "New User"},
    )
    assert signup.status_code == 200

    login = client.post(
        "/auth/login", json={"email": "newuser@example.com", "password": "correcthorse123"}
    )
    assert login.status_code == 200
    assert "flexshare_session" in login.cookies
    csrf_token = login.cookies["flexshare_csrf"]

    me = client.get("/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "newuser@example.com"

    # Mutating request without the CSRF header must be rejected...
    no_csrf = client.post("/listings", json={"title": "x", "price_cents": 100})
    assert no_csrf.status_code == 403

    # ...but succeeds once the header matches the cookie.
    with_csrf = client.post(
        "/listings",
        json={"title": "x", "price_cents": 100},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert with_csrf.status_code == 200


def test_login_with_wrong_password_rejected():
    client.post(
        "/auth/signup",
        json={"email": "wrongpw@example.com", "password": "correcthorse123", "full_name": "Wrong PW"},
    )
    resp = client.post("/auth/login", json={"email": "wrongpw@example.com", "password": "nope12345"})
    assert resp.status_code == 401
