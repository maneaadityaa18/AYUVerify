import pytest
import secrets
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import db

client = TestClient(app)

def test_login_success_collector():
    response = client.post("/api/v1/auth/login", json={
        "email": "collector@ayurverify.com",
        "password": "Password123!"
    })
    assert response.status_code == 200
    data = response.json()
    assert "accessToken" in data
    assert data["tokenType"] == "bearer"
    assert data["user"]["role"] == "COLLECTOR"
    assert data["user"]["participantId"].startswith("COL-")

def test_login_invalid_password():
    response = client.post("/api/v1/auth/login", json={
        "email": "collector@ayurverify.com",
        "password": "WrongPassword999!"
    })
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_CREDENTIALS"

def test_login_nonexistent_user():
    response = client.post("/api/v1/auth/login", json={
        "email": "nonexistent_ghost@ayurverify.com",
        "password": "Password123!"
    })
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_CREDENTIALS"

def test_auth_me_with_valid_token():
    # Login as collector
    login_res = client.post("/api/v1/auth/login", json={
        "email": "collector@ayurverify.com",
        "password": "Password123!"
    })
    token = login_res.json()["accessToken"]

    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == "collector@ayurverify.com"
    assert me_data["role"] == "COLLECTOR"

def test_auth_me_with_invalid_token():
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer bad_corrupted_token"})
    assert response.status_code == 401

def test_auth_me_missing_token():
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 403 or response.status_code == 401

def test_registration_success_participant():
    unique_email = f"col_{secrets.token_hex(4)}@ayurverify.com"
    reg_res = client.post("/api/v1/auth/register", json={
        "name": "Botanical Tester",
        "email": unique_email,
        "password": "SecurePassword123!",
        "role": "COLLECTOR",
        "organizationName": "Test Herbal Co",
        "location": "Kerala, India"
    })
    assert reg_res.status_code == 200
    reg_data = reg_res.json()
    assert reg_data["email"] == unique_email
    assert reg_data["role"] == "COLLECTOR"
    assert reg_data["participantId"].startswith("COL-")

    # Clean up test user
    db["users"].delete_one({"email": unique_email})

def test_registration_prevents_admin_escalation():
    unique_email = f"fake_admin_{secrets.token_hex(4)}@ayurverify.test"
    reg_res = client.post("/api/v1/auth/register", json={
        "name": "Attacker Admin",
        "email": unique_email,
        "password": "SecurePassword123!",
        "role": "ADMIN",
        "organizationName": "Rogue Org",
        "location": "Unknown"
    })
    assert reg_res.status_code == 403
    assert reg_res.json()["detail"]["code"] == "ADMIN_REGISTRATION_RESTRICTED"

def test_registration_duplicate_email_rejected():
    reg_res = client.post("/api/v1/auth/register", json={
        "name": "Duplicate Tester",
        "email": "collector@ayurverify.com",
        "password": "Password123!",
        "role": "COLLECTOR",
        "organizationName": "Dup Org",
        "location": "Gujarat"
    })
    assert reg_res.status_code == 400
    assert reg_res.json()["detail"]["code"] == "EMAIL_ALREADY_REGISTERED"
