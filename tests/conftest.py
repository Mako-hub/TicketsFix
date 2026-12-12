"""Pytest fixtures: isolated data directory + seeded demo database."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

DATA_DIR = Path(tempfile.mkdtemp(prefix="ticketsfix-tests-"))
os.environ["TF_DATA_DIR"] = str(DATA_DIR)
os.environ["TF_DB"] = str(DATA_DIR / "tickets.db")
os.environ["TF_UPLOAD_DIR"] = str(DATA_DIR / "uploads")
os.environ["TF_SEED"] = "1"
os.environ["TF_DEMO"] = "1"
os.environ["TF_COOKIE_SECURE"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

DEMO = {
    "admin": ("admin@ticketsfix.app", "Admin123!"),
    "agent": ("sofia@ticketsfix.app", "Agent123!"),
    "agent2": ("diego@ticketsfix.app", "Agent123!"),
    "requester": ("cliente@ticketsfix.app", "Client123!"),
}


def login(client: TestClient, role: str = "admin") -> dict:
    email, password = DEMO[role]
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    data = response.json()
    return {"X-CSRF-Token": data["csrf_token"]}


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin(client: TestClient) -> tuple[TestClient, dict]:
    return client, login(client, "admin")


@pytest.fixture()
def agent(client: TestClient) -> tuple[TestClient, dict]:
    return client, login(client, "agent")


@pytest.fixture()
def requester(client: TestClient) -> tuple[TestClient, dict]:
    return client, login(client, "requester")


def new_ticket(client: TestClient, headers: dict, **overrides) -> dict:
    payload = {
        "subject": "Ticket de prueba automatizada",
        "description": "Descripción generada por la suite de pruebas.",
        "priority": "normal",
        "tags": ["pytest"],
    }
    payload.update(overrides)
    response = client.post("/api/tickets", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()
