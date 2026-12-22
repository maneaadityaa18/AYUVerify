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

def get_profile(token: str):
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    return response.json()

def insert_batch(batch_id: str, identification_id: str, owner_id: str):
    db["batches"].insert_one({
        "batchId": batch_id,
        "identificationId": identification_id,
        "materialId": "MAT-001",
        "createdBy": owner_id,
        "currentOwner": owner_id,
        "currentOwnerId": owner_id,
        "journeyParticipants": [owner_id],
        "status": "READY_FOR_TRANSFER",
        "riskLevel": "LOW",
        "createdAt": "2026-08-20T10:00:00Z",
        "sourceLocation": "Patan",
        "history": [],
        "verificationRecords": [],
        "transferHistory": [],
    })

def test_transfer_non_owner_forbidden():
    collector_token = get_auth_token("collector@ayurverify.com")
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")
    collector = get_profile(collector_token)
    batch_id = f"AYV-TEST-{secrets.token_hex(4)}"
    insert_batch(batch_id, f"ID-NONOWNER-{secrets.token_hex(4)}", collector["participantId"])
    try:
        res = client.post(
            f"/api/v1/batches/{batch_id}/transfer",
            headers={"Authorization": f"Bearer {wholesaler_token}"},
            json={"recipientId": "DIS-0001", "note": "Illegal transfer attempt"}
        )
        assert res.status_code == 403
        assert res.json()["detail"]["code"] == "BATCH_NOT_OWNED"
    finally:
        db["batches"].delete_one({"batchId": batch_id})

def test_transfer_skipping_supply_chain_role_rejected():
    collector_token = get_auth_token("collector@ayurverify.com")
    collector = get_profile(collector_token)

    # Set batch to READY_FOR_TRANSFER temporarily for test
    test_batch_id = f"AYV-TEST-{secrets.token_hex(4)}"
    insert_batch(test_batch_id, f"ID-TEST-{secrets.token_hex(4)}", collector["participantId"])

    try:
        # Collector attempts to skip Wholesaler and transfer directly to Manufacturer
        skip_res = client.post(
            f"/api/v1/batches/{test_batch_id}/transfer",
            headers={"Authorization": f"Bearer {collector_token}"},
            json={
                "recipientId": "MAN-0001",
                "note": "Skipping wholesaler"
            }
        )
        assert skip_res.status_code == 400
        assert skip_res.json()["detail"]["code"] == "WRONG_NEXT_ROLE"
    finally:
        db["batches"].delete_one({"batchId": test_batch_id})

def test_transfer_accept_lifecycle_and_double_accept_prevention():
    collector_token = get_auth_token("collector@ayurverify.com")
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")
    distributor_token = get_auth_token("distributor@ayurverify.com")
    collector = get_profile(collector_token)
    wholesaler = get_profile(wholesaler_token)
    distributor = get_profile(distributor_token)

    test_batch_id = f"AYV-TRF-{secrets.token_hex(4)}"
    insert_batch(test_batch_id, f"ID-TRF-{secrets.token_hex(4)}", collector["participantId"])

    try:
        # 1. Collector transfers to Wholesaler (correct next role)
        trf_res = client.post(
            f"/api/v1/batches/{test_batch_id}/transfer",
            headers={"Authorization": f"Bearer {collector_token}"},
            json={
                "recipientId": wholesaler["participantId"],
                "note": "Fresh harvested batch delivery"
            }
        )
        assert trf_res.status_code == 200
        transfer_id = trf_res.json()["transferId"]

        # 2. Distributor tries to accept transfer meant for Wholesaler (rejected)
        unauth_accept = client.post(
            f"/api/v1/transfers/{transfer_id}/accept",
            headers={"Authorization": f"Bearer {distributor_token}"},
            json={
                "visualIntegrity": True,
                "weightMatch": True,
                "sealCheck": True,
                "remarks": "Physical checks completed correctly.",
            },
        )
        assert unauth_accept.status_code == 403

        # 3. Intended recipient (Wholesaler) accepts transfer
        accept_res = client.post(
            f"/api/v1/transfers/{transfer_id}/accept",
            headers={"Authorization": f"Bearer {wholesaler_token}"},
            json={
                "visualIntegrity": True,
                "weightMatch": True,
                "sealCheck": True,
                "remarks": "Physical checks completed correctly.",
            },
        )
        assert accept_res.status_code == 200
        assert accept_res.json()["status"] == "VERIFIED"

        updated_batch = db["batches"].find_one({"batchId": test_batch_id})
        assert updated_batch["currentOwner"] == wholesaler["participantId"]
        assert updated_batch["currentOwnerId"] == wholesaler["participantId"]
        assert updated_batch["status"] == "VERIFIED"
        assert updated_batch["verificationRecords"][-1]["decision"] == "ACCEPTED"
        assert db["transfers"].find_one({"transferId": transfer_id})["status"] == "ACCEPTED"

        # 4. Double accept attempt is rejected cleanly
        double_accept = client.post(
            f"/api/v1/transfers/{transfer_id}/accept",
            headers={"Authorization": f"Bearer {wholesaler_token}"},
            json={
                "visualIntegrity": True,
                "weightMatch": True,
                "sealCheck": True,
                "remarks": "Duplicate acceptance should fail.",
            },
        )
        assert double_accept.status_code == 400
        assert double_accept.json()["detail"]["code"] == "TRANSFER_ALREADY_ACCEPTED"

    finally:
        db["batches"].delete_one({"batchId": test_batch_id})
        db["transfers"].delete_many({"batchId": test_batch_id})
