import os
import time
from uuid import uuid4

import httpx
import pytest

API_URL = os.environ.get("TEST_BASE_URL", "http://127.0.0.1:8765")
ORIGIN = os.environ.get("TEST_ORIGIN", "http://localhost:8765")
PASSWORD = "Example-Password-58"


@pytest.fixture(scope="session")
def client():
    with httpx.Client(base_url=API_URL, timeout=7, trust_env=False) as http:
        yield http


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", data={
        "grant_type": "password",
        "username": email,
        "password": password,
    })


def bearer(response):
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def register(client):
    data = {"name": "Проверка КТ‑6", "email": f"u-{uuid4().hex}@example.com", "password": PASSWORD}
    response = client.post("/auth/register", json=data)
    assert response.status_code == 201, response.text
    return data, response.json()


@pytest.fixture
def user(client):
    data, account = register(client)
    return bearer(login(client, data["email"])), account


@pytest.fixture
def admin(client):
    return bearer(login(client, os.environ["TEST_ADMIN_EMAIL"], os.environ["TEST_ADMIN_PASSWORD"]))


def new_ticket(client, auth, title="Проверка очереди"):
    response = client.post(
        "/tickets", headers=auth,
        json={"title": title, "description": "Регистрируем обращение в поддержку."},
    )
    assert response.status_code == 201, response.text
    return response.json()


def wait_for_notification(client, auth, ticket_id):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        response = client.get("/notifications", headers=auth)
        assert response.status_code == 200, response.text
        items = [item for item in response.json()["items"] if item["ticket_id"] == ticket_id]
        if items:
            assert len(items) == 1
            return items[0]
        time.sleep(0.35)
    pytest.fail("Celery did not deliver the notification")


def test_health_and_frontend(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "HelpDesk" in client.get("/").text
    assert client.get("/assets/app.js").status_code == 200
    assert "/auth/login" in client.get("/openapi.json").json()["paths"]


def test_registration_login_and_token_validation(client):
    data, account = register(client)
    assert account["role"] == "user"
    assert "password" not in account and "password_hash" not in account
    assert client.post("/auth/register", json=data).status_code == 409
    assert login(client, data["email"], "incorrect").status_code == 401
    token_response = login(client, data["email"].upper())
    assert token_response.headers["cache-control"] == "no-store"
    auth = bearer(token_response)
    assert client.get("/auth/me", headers=auth).json()["email"] == account["email"]
    assert client.get("/auth/me").status_code == 401
    invalid_token = auth["Authorization"].split()[-1].split(".")
    invalid_token[2] = ("A" if invalid_token[2][0] != "A" else "B") + invalid_token[2][1:]
    assert client.get("/auth/me", headers={"Authorization": "Bearer " + ".".join(invalid_token)}).status_code == 401


def test_registration_rejects_admin_role(client):
    response = client.post("/auth/register", json={
        "name": "Проверка", "email": f"{uuid4().hex}@example.com",
        "password": PASSWORD, "role": "admin",
    })
    assert response.status_code == 422


def test_ticket_ownership_search_and_paging(client, user):
    auth, account = user
    ticket = new_ticket(client, auth, "Пропал доступ")
    new_ticket(client, auth, "Другой запрос")
    assert ticket["owner_id"] == account["id"]
    assert ticket["status"] == "open"
    response = client.get("/tickets", headers=auth, params={"q": "доступ"})
    assert response.status_code == 200, response.text
    assert [row["id"] for row in response.json()["items"]] == [ticket["id"]]
    assert response.json()["counts"]["open"] == 2
    assert client.get("/tickets", headers=auth, params={"q": "%"}).json()["total"] == 0
    assert len(client.get("/tickets?limit=1&offset=1", headers=auth).json()["items"]) == 1
    other_data, _ = register(client)
    other_auth = bearer(login(client, other_data["email"]))
    assert client.get("/tickets", headers=other_auth).json()["total"] == 0
    assert client.get(f"/tickets/{ticket['id']}", headers=other_auth).status_code == 404


def test_admin_can_change_status_and_user_cannot(client, user, admin):
    auth, _ = user
    ticket = new_ticket(client, auth)
    path = f"/admin/tickets/{ticket['id']}"
    assert client.get("/admin/tickets", headers=auth).status_code == 403
    assert client.patch(path, headers=auth, json={"status": "resolved"}).status_code == 403
    assert client.get("/auth/me", headers=admin).json()["role"] == "admin"
    assert client.get("/admin/tickets", headers=admin, params={"q": ticket["title"]}).json()["total"] >= 1
    assert client.patch(path, headers=admin, json={"status": "unknown"}).status_code == 422
    response = client.patch(path, headers=admin, json={"status": "resolved"})
    assert response.status_code == 200, response.text
    assert client.get(f"/tickets/{ticket['id']}", headers=auth).json()["status"] == "resolved"


def test_celery_delivery_and_mark_read(client, user):
    auth, _ = user
    ticket = new_ticket(client, auth, "Фоновое уведомление")
    notice = wait_for_notification(client, auth, ticket["id"])
    assert "Фоновое уведомление" in notice["message"]
    assert notice["read_at"] is None
    other_data, _ = register(client)
    other_auth = bearer(login(client, other_data["email"]))
    path = f"/notifications/{notice['id']}/read"
    assert client.patch(path, headers=other_auth).status_code == 404
    assert client.get("/notifications", headers=auth).json()["unread"] == 1
    action = client.patch(path, headers=auth)
    assert action.status_code == 200 and action.json()["read_at"]
    assert client.patch(path, headers=auth).json()["read_at"] == action.json()["read_at"]
    assert client.get("/notifications", headers=auth).json()["unread"] == 0


def test_cors_explicit_origin(client):
    headers = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    allowed = client.options("/auth/login", headers={**headers, "Origin": ORIGIN})
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == ORIGIN
    denied = client.options("/auth/login", headers={**headers, "Origin": "https://other.example.com"})
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers


def test_login_rate_limit(client):
    email = f"missing-{uuid4().hex}@example.com"
    for _ in range(10):
        assert login(client, email, "incorrect").status_code == 401
    limited = login(client, email, "incorrect")
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) > 0
