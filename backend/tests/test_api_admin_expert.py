import pytest
import secrets
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import db

client = TestClient(app)

def get_auth_token(email: str, password: str = "Password123!"):
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login_res.status_code == 200
    return login_res.json()["accessToken"]

def get_profile(token: str):
    profile_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert profile_res.status_code == 200
    return profile_res.json()

def test_admin_summary_access_control():
    collector_token = get_auth_token("collector@ayurverify.com")
    admin_token = get_auth_token("admin@ayurverify.com")

    # Collector rejected from admin summary
    forbidden_res = client.get("/api/v1/admin/summary", headers={"Authorization": f"Bearer {collector_token}"})
    assert forbidden_res.status_code == 403

    # Admin successfully accesses summary
    admin_res = client.get("/api/v1/admin/summary", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_res.status_code == 200
    data = admin_res.json()
    assert "registeredParticipants" in data
    assert "activeBatches" in data
    assert "totalInferences" in data
    assert data["systemHealth"] == "OPERATIONAL"

def test_admin_users_list_and_password_exclusion():
    collector_token = get_auth_token("collector@ayurverify.com")
    admin_token = get_auth_token("admin@ayurverify.com")

    # Non-admin rejected
    forbidden_res = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {collector_token}"})
    assert forbidden_res.status_code == 403

    # Admin receives user directory with sensitive password hashes excluded
    admin_res = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_res.status_code == 200
    users = admin_res.json()
    assert isinstance(users, list)
    assert len(users) > 0
    for u in users:
        assert "hashedPassword" not in u
        assert "participantId" in u
        assert "role" in u

def test_expert_reviews_authorization():
    collector_token = get_auth_token("collector@ayurverify.com")
    expert_token = get_auth_token("expert@ayurverify.com")
    admin_token = get_auth_token("admin@ayurverify.com")

    # Collector rejected
    col_res = client.get("/api/v1/expert/reviews", headers={"Authorization": f"Bearer {collector_token}"})
    assert col_res.status_code == 403

    # Expert permitted
    exp_res = client.get("/api/v1/expert/reviews", headers={"Authorization": f"Bearer {expert_token}"})
    assert exp_res.status_code == 200
    assert isinstance(exp_res.json(), list)

    # Admin permitted
    adm_res = client.get("/api/v1/expert/reviews", headers={"Authorization": f"Bearer {admin_token}"})
    assert adm_res.status_code == 200
    assert isinstance(adm_res.json(), list)

def test_report_issue_and_expert_decision_flow():
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")
    expert_token = get_auth_token("expert@ayurverify.com")
    wholesaler = get_profile(wholesaler_token)
    expert = get_profile(expert_token)

    test_batch_id = f"AYV-EXP-{secrets.token_hex(4)}"
    identification_id = f"ID-EXP-{secrets.token_hex(4)}"
    db["batches"].insert_one({
        "batchId": test_batch_id,
        "identificationId": identification_id,
        "materialId": "MAT-001",
        "createdBy": "test-collector",
        "currentOwner": wholesaler["participantId"],
        "currentOwnerId": wholesaler["participantId"],
        "journeyParticipants": ["test-collector", wholesaler["participantId"]],
        "status": "VERIFIED",
        "verificationStatus": "Verified by Wholesaler",
        "expertReviewRequired": False,
        "riskLevel": "LOW",
        "createdAt": "2026-08-20T10:00:00Z",
        "sourceLocation": "Ahmedabad",
        "history": [],
        "verificationRecords": []
    })

    try:
        # 1. Custodian (wholesaler) reports an issue
        report_res = client.post(
            f"/api/v1/batches/{test_batch_id}/report-issue",
            headers={"Authorization": f"Bearer {wholesaler_token}"},
            json={
                "reason": "Suspicious leaf texture",
                "description": "Leaf appearance does not match typical Aloe vera gel volume."
            }
        )
        assert report_res.status_code == 200
        assert report_res.json()["status"] == "PENDING_EXPERT_REVIEW"

        # Check batch status in database
        flagged_batch = db["batches"].find_one({"batchId": test_batch_id})
        assert flagged_batch["status"] == "PENDING_EXPERT_REVIEW"
        assert flagged_batch["reportedIssue"]["reason"] == "Suspicious leaf texture"

        # 2. Expert reviews and submits decision (APPROVE)
        decision_res = client.post(
            f"/api/v1/expert/reviews/{test_batch_id}/decision",
            headers={"Authorization": f"Bearer {expert_token}"},
            json={
                "decision": "APPROVE",
                "notes": "Gel thickness verified via secondary morphological inspection."
            }
        )
        assert decision_res.status_code == 200
        assert decision_res.json()["status"] == "VERIFIED"

        # Check cleared status in database
        cleared_batch = db["batches"].find_one({"batchId": test_batch_id})
        assert cleared_batch["status"] == "VERIFIED"
        assert cleared_batch["verificationRecords"][-1]["decision"] == "APPROVE"
        assert cleared_batch["verificationRecords"][-1]["verifiedBy"] == expert["participantId"]

    finally:
        db["batches"].delete_one({"batchId": test_batch_id})
