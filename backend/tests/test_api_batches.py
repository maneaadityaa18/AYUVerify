import pytest
import secrets
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import db

client = TestClient(app)

def get_auth_token(email: str = "collector@ayurverify.com", password: str = "Password123!"):
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login_res.status_code == 200
    return login_res.json()["accessToken"]

def test_batch_creation_collector_only():
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")
    response = client.post(
        "/api/v1/batches",
        headers={"Authorization": f"Bearer {wholesaler_token}"},
        json={
            "identificationId": "ID-2026-FAKE",
            "materialId": "MAT-001",
            "sourceLocation": "Patan"
        }
    )
    assert response.status_code == 403
    assert "only collector" in response.json()["detail"].lower()

def test_batch_creation_nonexistent_identification():
    collector_token = get_auth_token("collector@ayurverify.com")
    response = client.post(
        "/api/v1/batches",
        headers={"Authorization": f"Bearer {collector_token}"},
        json={
            "identificationId": f"ID-NONEXISTENT-{secrets.token_hex(4)}",
            "materialId": "MAT-001",
            "sourceLocation": "Patan"
        }
    )
    assert response.status_code == 404

def test_batch_detail_and_public_qr_passport():
    collector_token = get_auth_token("collector@ayurverify.com")

    # Fetch existing batch from database to test
    sample_batch = db["batches"].find_one()
    assert sample_batch is not None
    batch_id = sample_batch["batchId"]

    # Authenticated detail endpoint
    detail_res = client.get(
        f"/api/v1/batches/{batch_id}",
        headers={"Authorization": f"Bearer {collector_token}"}
    )
    assert detail_res.status_code == 200
    detail_data = detail_res.json()
    assert detail_data["batchId"] == batch_id
    assert "material" in detail_data
    assert "history" in detail_data

    # Public QR passport endpoint (accessible without token)
    public_res = client.get(f"/api/v1/public/batches/{batch_id}")
    assert public_res.status_code == 200
    public_data = public_res.json()
    assert public_data["batchId"] == batch_id
    assert "materialName" in public_data
    assert "status" in public_data
    assert "timeline" in public_data

    # Verify public endpoint DOES NOT expose internal private fields
    assert "notes" not in public_data
    assert "reportedIssue" not in public_data
    assert "createdByInfo" not in public_data

def test_public_qr_nonexistent_batch():
    public_res = client.get("/api/v1/public/batches/AYV-NONEXISTENT-99999")
    assert public_res.status_code == 404

def test_verify_batch_requires_custody():
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")

    # Find batch owned by collector COL-0001
    col_batch = db["batches"].find_one({"currentOwner": "COL-0001"})
    assert col_batch is not None
    batch_id = col_batch["batchId"]

    # Wholesaler attempts to verify batch while collector still holds custody
    verify_res = client.post(
        f"/api/v1/batches/{batch_id}/verify",
        headers={"Authorization": f"Bearer {wholesaler_token}"},
        json={
            "visualIntegrity": True,
            "weightMatch": True,
            "sealCheck": True,
            "comments": "Attempting unauthorized verification"
        }
    )
    assert verify_res.status_code == 403
    assert "custody" in verify_res.json()["detail"].lower()
