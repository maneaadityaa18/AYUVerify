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

def test_transfer_non_owner_forbidden():
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")

    # Batch owned by collector
    batch = db["batches"].find_one({"currentOwner": "COL-0001"})
    assert batch is not None
    batch_id = batch["batchId"]

    # Wholesaler tries to initiate transfer of collector's batch
    res = client.post(
        f"/api/v1/batches/{batch_id}/transfer",
        headers={"Authorization": f"Bearer {wholesaler_token}"},
        json={
            "recipientId": "DIS-0001",
            "note": "Illegal transfer attempt"
        }
    )
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "BATCH_NOT_OWNED"

def test_transfer_skipping_supply_chain_role_rejected():
    collector_token = get_auth_token("collector@ayurverify.com")

    # Set batch to READY_FOR_TRANSFER temporarily for test
    test_batch_id = f"AYV-TEST-{secrets.token_hex(4)}"
    db["batches"].insert_one({
        "batchId": test_batch_id,
        "identificationId": "ID-TEST-001",
        "materialId": "MAT-001",
        "createdBy": "COL-0001",
        "currentOwner": "COL-0001",
        "status": "READY_FOR_TRANSFER",
        "riskLevel": "LOW",
        "createdAt": "2026-08-20T10:00:00Z",
        "sourceLocation": "Patan",
        "history": [],
        "verificationRecords": []
    })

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

    test_batch_id = f"AYV-TRF-{secrets.token_hex(4)}"
    db["batches"].insert_one({
        "batchId": test_batch_id,
        "identificationId": "ID-TRF-001",
        "materialId": "MAT-001",
        "createdBy": "COL-0001",
        "currentOwner": "COL-0001",
        "status": "READY_FOR_TRANSFER",
        "riskLevel": "LOW",
        "createdAt": "2026-08-20T10:00:00Z",
        "sourceLocation": "Patan",
        "history": [],
        "verificationRecords": []
    })

    try:
        # 1. Collector transfers to Wholesaler (correct next role)
        trf_res = client.post(
            f"/api/v1/batches/{test_batch_id}/transfer",
            headers={"Authorization": f"Bearer {collector_token}"},
            json={
                "recipientId": "WHO-0001",
                "note": "Fresh harvested batch delivery"
            }
        )
        assert trf_res.status_code == 200
        transfer_id = trf_res.json()["transferId"]

        # 2. Distributor tries to accept transfer meant for Wholesaler (rejected)
        unauth_accept = client.post(
            f"/api/v1/transfers/{transfer_id}/accept",
            headers={"Authorization": f"Bearer {distributor_token}"}
        )
        assert unauth_accept.status_code == 403

        # 3. Intended recipient (Wholesaler) accepts transfer
        accept_res = client.post(
            f"/api/v1/transfers/{transfer_id}/accept",
            headers={"Authorization": f"Bearer {wholesaler_token}"}
        )
        assert accept_res.status_code == 200
        assert accept_res.json()["status"] == "TRANSFER_ACCEPTED"

        # Check custody updated in database
        updated_batch = db["batches"].find_one({"batchId": test_batch_id})
        assert updated_batch["currentOwner"] == "WHO-0001"
        assert updated_batch["status"] == "TRANSFER_ACCEPTED"

        # 4. Double accept attempt is rejected cleanly
        double_accept = client.post(
            f"/api/v1/transfers/{transfer_id}/accept",
            headers={"Authorization": f"Bearer {wholesaler_token}"}
        )
        assert double_accept.status_code == 400
        assert double_accept.json()["detail"]["code"] == "TRANSFER_ALREADY_ACCEPTED"

    finally:
        db["batches"].delete_one({"batchId": test_batch_id})
        db["transfers"].delete_many({"batchId": test_batch_id})
