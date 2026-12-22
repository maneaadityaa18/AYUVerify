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
    profile = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {collector_token}"}).json()
    batch_id = f"AYV-TEST-{secrets.token_hex(4)}"
    db["batches"].insert_one({
        "batchId": batch_id,
        "identificationId": f"ID-DETAIL-{secrets.token_hex(4)}",
        "materialId": "MAT-001",
        "createdBy": profile["participantId"],
        "currentOwner": profile["participantId"],
        "status": "READY_FOR_TRANSFER",
        "riskLevel": "LOW",
        "createdAt": "2026-08-20T10:00:00Z",
        "sourceLocation": "Patan",
        "history": [],
        "verificationRecords": [],
    })

    try:
        detail_res = client.get(
            f"/api/v1/batches/{batch_id}",
            headers={"Authorization": f"Bearer {collector_token}"}
        )
        assert detail_res.status_code == 200
        detail_data = detail_res.json()
        assert detail_data["batchId"] == batch_id
        assert detail_data["currentOwnerId"] == profile["participantId"]
        assert "material" in detail_data
        assert "history" in detail_data

        public_res = client.get(f"/api/v1/public/batches/{batch_id}")
        assert public_res.status_code == 200
        public_data = public_res.json()
        assert public_data["batchId"] == batch_id
        assert "materialName" in public_data
        assert "status" in public_data
        assert "timeline" in public_data
        assert "notes" not in public_data
        assert "reportedIssue" not in public_data
        assert "createdByInfo" not in public_data
    finally:
        db["batches"].delete_one({"batchId": batch_id})

def test_public_qr_nonexistent_batch():
    public_res = client.get("/api/v1/public/batches/AYV-NONEXISTENT-99999")
    assert public_res.status_code == 404

def test_verify_batch_requires_custody():
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")
    collector_token = get_auth_token("collector@ayurverify.com")
    collector = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {collector_token}"}).json()
    batch_id = f"AYV-TEST-{secrets.token_hex(4)}"
    db["batches"].insert_one({
        "batchId": batch_id,
        "identificationId": f"ID-VERIFY-{secrets.token_hex(4)}",
        "materialId": "MAT-001",
        "createdBy": collector["participantId"],
        "currentOwner": collector["participantId"],
        "status": "READY_FOR_TRANSFER",
        "sourceLocation": "Patan",
        "history": [],
        "verificationRecords": [],
    })

    try:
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
    finally:
        db["batches"].delete_one({"batchId": batch_id})
