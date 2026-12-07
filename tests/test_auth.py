"""The operator API's sign-in: a password is checked against its hash, a token names its user, and only an enabled
account signed in with a valid token is served."""
import os
from datetime import timedelta

import jwt
import psycopg2
import pytest
from fastapi.testclient import TestClient

from app.server.api import create_app
from app.server.auth import ALGORITHM, SECRET_KEY, create_access_token, get_password_hash, verify_password


@pytest.fixture
def auth_client(test_db):
    """The real app on a clean users table (`test_db`), with authentication left in place."""
    with TestClient(create_app()) as client:
        yield client


def _a_user(name: str, *, disabled: bool = False) -> None:
    with psycopg2.connect(os.environ["AUTH_DB_URL"]) as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO users (username, hashed_password, disabled) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                    (name, get_password_hash("testpass"), disabled))


def _sign_in(client, name: str, password: str):
    return client.post("/api/auth/token", data={"username": name, "password": password},
                       headers={"Content-Type": "application/x-www-form-urlencoded"})


def test_a_password_matches_only_its_own_hash():
    hashed = get_password_hash("my_secret_password")
    assert verify_password("my_secret_password", hashed)
    assert not verify_password("wrong_password", hashed)
    assert not verify_password("my_secret_password", "bad_hash_format")


@pytest.mark.parametrize("expires", [timedelta(minutes=5), None])
def test_a_token_names_its_user_and_expires(expires):
    payload = jwt.decode(create_access_token({"sub": "testuser"}, expires_delta=expires), SECRET_KEY,
                         algorithms=[ALGORITHM])
    assert payload["sub"] == "testuser" and "exp" in payload


def test_signing_in_with_the_right_password_gives_a_bearer_token(auth_client):
    _a_user("testuser")

    response = _sign_in(auth_client, "testuser", "testpass")

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer" and response.json()["access_token"]


@pytest.mark.parametrize("name, password", [("testuser", "wrongpass"), ("nonexistent", "testpass")])
def test_a_wrong_password_or_an_unknown_user_is_refused(auth_client, name, password):
    _a_user("testuser")

    assert _sign_in(auth_client, name, password).status_code == 401


def _me(client, name: str):
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {create_access_token({'sub': name})}"})


def test_a_signed_in_account_is_served_its_own_record(auth_client):
    _a_user("testuser")

    response = _me(auth_client, "testuser")

    assert response.status_code == 200 and response.json()["username"] == "testuser"


def test_a_disabled_account_is_forbidden_not_a_bad_request(auth_client):
    _a_user("testuser", disabled=True)

    assert _me(auth_client, "testuser").status_code == 403


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer bad_token"}])
def test_no_token_or_a_bad_one_is_refused(auth_client, headers):
    assert auth_client.get("/api/auth/me", headers=headers).status_code == 401
