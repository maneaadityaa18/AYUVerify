from concurrent.futures import ThreadPoolExecutor
import secrets

import pytest
from fastapi.testclient import TestClient

from backend.app.database import db
from backend.app.main import app


client = TestClient(app)
PASSWORD = "Password123!"
ACCOUNTS = {
    "COLLECTOR": "collector@ayurverify.com",
    "WHOLESALER": "wholesaler@ayurverify.com",
    "DISTRIBUTOR": "distributor@ayurverify.com",
    "MANUFACTURER": "manufacturer@ayurverify.com",
    "EXPERT": "expert@ayurverify.com",
    "ADMIN": "admin@ayurverify.com",
}
ACCEPTANCE = {
    "visualIntegrity": True,
    "weightMatch": True,
    "sealCheck": True,
    "remarks": "Physical material, weight, and package seal checked.",
}


def sign_in(role: str) -> tuple[str, dict]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ACCOUNTS[role], "password": PASSWORD},
    )
    assert response.status_code == 200
    token = response.json()["accessToken"]
    profile = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    return token, profile


@pytest.fixture
def create_test_batch():
    created = []

    def create(collector_token: str, collector: dict, confidence: float = 0.95):
        suffix = secrets.token_hex(6).upper()
        identification_id = f"ID-E2E-{suffix}"
        identification = {
            "identificationId": identification_id,
            "userId": collector["participantId"],
            "material": {
                "id": "MAT-001",
                "name": "Aloevera",
                "scientificName": "Aloe barbadensis miller",
            },
            "confidence": confidence,
            "riskLevel": "LOW" if confidence >= 0.7 else "MEDIUM",
            "detections": [{
                "class_id": 0,
                "class_name": "Aloevera",
                "confidence": confidence,
                "normalized_bbox": {"x1": 0.1, "y1": 0.1, "x2": 0.9, "y2": 0.9},
            }],
            "imageUrl": f"/uploads/{identification_id}.jpg",
            "createdAt": "2026-12-22T00:00:00Z",
        }
        db["identifications"].insert_one(identification)
        response = client.post(
            "/api/v1/batches",
            headers={"Authorization": f"Bearer {collector_token}"},
            json={
                "identificationId": identification_id,
                "materialId": "MAT-001",
                "sourceLocation": "Patan, Gujarat",
                "notes": "E2E supply-chain test batch",
            },
        )
        assert response.status_code == 200, response.text
        batch_id = response.json()["batchId"]
        created.append((batch_id, identification_id))
        return batch_id, response.json()

    yield create

    for batch_id, identification_id in created:
        db["transfers"].delete_many({"batchId": batch_id})
        db["batches"].delete_one({"batchId": batch_id})
        db["identifications"].delete_one({"identificationId": identification_id})


def send_transfer(batch_id: str, sender_token: str, recipient: dict) -> str:
    response = client.post(
        f"/api/v1/batches/{batch_id}/transfer",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"recipientId": recipient["participantId"], "note": "E2E custody handoff"},
    )
    assert response.status_code == 200, response.text
    return response.json()["transferId"]


def accept_transfer(transfer_id: str, recipient_token: str, payload: dict = ACCEPTANCE):
    return client.post(
        f"/api/v1/transfers/{transfer_id}/accept",
        headers={"Authorization": f"Bearer {recipient_token}"},
        json=payload,
    )


def test_complete_collector_to_manufacturer_lifecycle(create_test_batch):
    collector_token, collector = sign_in("COLLECTOR")
    wholesaler_token, wholesaler = sign_in("WHOLESALER")
    distributor_token, distributor = sign_in("DISTRIBUTOR")
    manufacturer_token, manufacturer = sign_in("MANUFACTURER")
    expert_token, expert = sign_in("EXPERT")
    admin_token, _ = sign_in("ADMIN")
    batch_id, created = create_test_batch(collector_token, collector)

    assert created["batchId"].startswith("AYV-2026-")
    assert created["currentOwner"] == collector["participantId"]
    assert created["status"] == "READY_FOR_TRANSFER"
    creation_event = created["history"][0]
    assert creation_event["eventId"]
    assert creation_event["actorOrganization"] == collector["organizationName"]
    assert creation_event["fromStatus"] is None
    assert creation_event["toStatus"] == "READY_FOR_TRANSFER"
    assert creation_event["fromCustodian"] is None
    assert creation_event["toCustodian"] == collector["participantId"]

    outsider_detail = client.get(
        f"/api/v1/batches/{batch_id}",
        headers={"Authorization": f"Bearer {expert_token}"},
    )
    assert outsider_detail.status_code == 403

    skipped_handoff = client.post(
        f"/api/v1/batches/{batch_id}/transfer",
        headers={"Authorization": f"Bearer {collector_token}"},
        json={"recipientId": manufacturer["participantId"]},
    )
    assert skipped_handoff.status_code == 400
    assert skipped_handoff.json()["detail"]["code"] == "WRONG_NEXT_ROLE"

    unauthorized_transfer = client.post(
        f"/api/v1/batches/{batch_id}/transfer",
        headers={"Authorization": f"Bearer {expert_token}"},
        json={"recipientId": wholesaler["participantId"]},
    )
    assert unauthorized_transfer.status_code == 403

    # Collector -> Wholesaler: ownership stays with sender while pending.
    first_transfer_id = send_transfer(batch_id, collector_token, wholesaler)
    batch = db["batches"].find_one({"batchId": batch_id})
    assert batch["currentOwner"] == collector["participantId"]
    assert batch["currentOwnerId"] == collector["participantId"]
    assert batch["status"] == "TRANSFER_PENDING"
    transfer_event = next(
        event for event in batch["history"] if event.get("transferId") == first_transfer_id
    )
    assert transfer_event["type"] == "TRANSFER_REQUESTED"
    assert transfer_event["fromStatus"] == "READY_FOR_TRANSFER"
    assert transfer_event["toStatus"] == "TRANSFER_PENDING"
    assert transfer_event["fromCustodian"] == collector["participantId"]
    assert transfer_event["toCustodian"] == collector["participantId"]
    assert transfer_event["intendedCustodian"] == wholesaler["participantId"]
    first_transfer = db["transfers"].find_one({"transferId": first_transfer_id})
    assert first_transfer["senderRole"] == "COLLECTOR"
    assert first_transfer["recipientRole"] == "WHOLESALER"

    duplicate = client.post(
        f"/api/v1/batches/{batch_id}/transfer",
        headers={"Authorization": f"Bearer {collector_token}"},
        json={"recipientId": wholesaler["participantId"]},
    )
    assert duplicate.status_code in (400, 409)

    who_incoming = client.get(
        "/api/v1/transfers/incoming",
        headers={"Authorization": f"Bearer {wholesaler_token}"},
    ).json()
    assert any(item["transferId"] == first_transfer_id for item in who_incoming)
    distributor_incoming = client.get(
        "/api/v1/transfers/incoming",
        headers={"Authorization": f"Bearer {distributor_token}"},
    ).json()
    assert not any(item["transferId"] == first_transfer_id for item in distributor_incoming)
    transfer_card = next(item for item in who_incoming if item["transferId"] == first_transfer_id)
    assert transfer_card["identification"]["imageUrl"].endswith(".jpg")
    assert transfer_card["sourceLocation"] == "Patan, Gujarat"
    assert transfer_card["collectorInfo"]["participantId"] == collector["participantId"]

    wrong_acceptor = accept_transfer(first_transfer_id, distributor_token)
    assert wrong_acceptor.status_code == 403

    failed_physical_check = accept_transfer(
        first_transfer_id,
        wholesaler_token,
        {**ACCEPTANCE, "visualIntegrity": False},
    )
    assert failed_physical_check.status_code == 422
    assert db["batches"].find_one({"batchId": batch_id})["currentOwner"] == collector["participantId"]

    accepted = accept_transfer(first_transfer_id, wholesaler_token)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "VERIFIED"
    batch = db["batches"].find_one({"batchId": batch_id})
    assert batch["currentOwner"] == wholesaler["participantId"]
    assert batch["verificationStatus"] == "Verified by Wholesaler"
    assert batch["verificationRecords"][-1]["decision"] == "ACCEPTED"
    assert db["transfers"].find_one({"transferId": first_transfer_id})["status"] == "ACCEPTED"
    acceptance_event = next(
        event for event in batch["history"] if event.get("type") == "TRANSFER_ACCEPTED"
    )
    assert acceptance_event["eventId"] != transfer_event["eventId"]
    assert acceptance_event["transferId"] == first_transfer_id
    assert acceptance_event["fromStatus"] == "TRANSFER_PENDING"
    assert acceptance_event["toStatus"] == "VERIFIED"
    assert acceptance_event["fromCustodian"] == collector["participantId"]
    assert acceptance_event["toCustodian"] == wholesaler["participantId"]

    # Wholesaler -> Distributor -> Manufacturer, with physical checks at each stop.
    second_transfer_id = send_transfer(batch_id, wholesaler_token, distributor)
    assert accept_transfer(second_transfer_id, distributor_token).status_code == 200
    assert db["batches"].find_one({"batchId": batch_id})["currentOwnerId"] == distributor["participantId"]

    third_transfer_id = send_transfer(batch_id, distributor_token, manufacturer)
    completed = accept_transfer(third_transfer_id, manufacturer_token)
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"

    final_batch = db["batches"].find_one({"batchId": batch_id})
    assert final_batch["batchId"] == created["batchId"]
    assert final_batch["currentOwner"] == manufacturer["participantId"]
    assert final_batch["currentOwnerId"] == manufacturer["participantId"]
    assert final_batch["status"] == "COMPLETED"
    assert final_batch["verificationStatus"] == "Verified by Manufacturer — Supply Chain Completed"
    event_ids = [event["eventId"] for event in final_batch["history"]]
    assert len(event_ids) == len(set(event_ids))
    assert all(event.get("actorOrganization") for event in final_batch["history"])
    assert [record["actorRole"] for record in final_batch["verificationRecords"] if record.get("verificationType") == "TRANSFER_ACCEPTANCE"] == [
        "WHOLESALER", "DISTRIBUTOR", "MANUFACTURER"
    ]
    assert [event["status"] for event in final_batch["transferHistory"]] == [
        "PENDING", "ACCEPTED", "PENDING", "ACCEPTED", "PENDING", "ACCEPTED"
    ]

    completed_transfer = client.post(
        f"/api/v1/batches/{batch_id}/transfer",
        headers={"Authorization": f"Bearer {manufacturer_token}"},
        json={"recipientId": collector["participantId"]},
    )
    assert completed_transfer.status_code == 400
    assert client.get(
        f"/api/v1/batches/{batch_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    ).status_code == 200


@pytest.mark.parametrize("reject_stage", [1, 2, 3])
def test_rejection_terminates_batch_at_each_recipient_stage(create_test_batch, reject_stage):
    collector_token, collector = sign_in("COLLECTOR")
    wholesaler_token, wholesaler = sign_in("WHOLESALER")
    distributor_token, distributor = sign_in("DISTRIBUTOR")
    manufacturer_token, manufacturer = sign_in("MANUFACTURER")
    batch_id, _ = create_test_batch(collector_token, collector)
    stages = [
        (collector_token, wholesaler_token, wholesaler),
        (wholesaler_token, distributor_token, distributor),
        (distributor_token, manufacturer_token, manufacturer),
    ]

    for stage_number, (sender_token, recipient_token, recipient) in enumerate(stages, start=1):
        transfer_id = send_transfer(batch_id, sender_token, recipient)
        if stage_number == reject_stage:
            response = client.post(
                f"/api/v1/transfers/{transfer_id}/reject",
                headers={"Authorization": f"Bearer {recipient_token}"},
                json={"reason": f"Physical inspection rejected at stage {stage_number}."},
            )
            assert response.status_code == 200
            batch = db["batches"].find_one({"batchId": batch_id})
            sender = sign_in(["COLLECTOR", "WHOLESALER", "DISTRIBUTOR"][stage_number - 1])[1]
            assert batch["currentOwner"] == sender["participantId"]
            assert batch["status"] == "REJECTED"
            assert batch["verificationRecords"][-1]["decision"] == "REJECTED"
            rejection_event = batch["history"][-1]
            assert rejection_event["eventId"]
            assert rejection_event["transferId"] == transfer_id
            assert rejection_event["fromStatus"] == "TRANSFER_PENDING"
            assert rejection_event["toStatus"] == "REJECTED"
            assert rejection_event["fromCustodian"] == sender["participantId"]
            assert rejection_event["toCustodian"] == sender["participantId"]
            assert db["transfers"].find_one({"transferId": transfer_id})["status"] == "REJECTED"

            next_role = ["DISTRIBUTOR", "MANUFACTURER", "COLLECTOR"][stage_number - 1]
            next_token, _ = sign_in(next_role)
            incoming = client.get(
                "/api/v1/transfers/incoming",
                headers={"Authorization": f"Bearer {next_token}"},
            ).json()
            assert not any(item["batchId"] == batch_id for item in incoming)
            blocked = client.post(
                f"/api/v1/batches/{batch_id}/transfer",
                headers={"Authorization": f"Bearer {sender_token}"},
                json={"recipientId": recipient["participantId"]},
            )
            assert blocked.status_code == 400
            return

        assert accept_transfer(transfer_id, recipient_token).status_code == 200


def test_low_confidence_requires_expert_decision_and_preserves_custody(create_test_batch):
    collector_token, collector = sign_in("COLLECTOR")
    wholesaler_token, wholesaler = sign_in("WHOLESALER")
    expert_token, expert = sign_in("EXPERT")
    admin_token, _ = sign_in("ADMIN")
    batch_id, created = create_test_batch(collector_token, collector, confidence=0.42)

    assert created["status"] == "PENDING_EXPERT_REVIEW"
    before = db["batches"].find_one({"batchId": batch_id})
    assert before["currentOwner"] == collector["participantId"]
    transfer_blocked = client.post(
        f"/api/v1/batches/{batch_id}/transfer",
        headers={"Authorization": f"Bearer {collector_token}"},
        json={"recipientId": wholesaler["participantId"]},
    )
    assert transfer_blocked.status_code == 400

    reviews = client.get(
        "/api/v1/expert/reviews",
        headers={"Authorization": f"Bearer {expert_token}"},
    ).json()
    assert any(review["batchId"] == batch_id for review in reviews)
    detail = client.get(
        f"/api/v1/expert/reviews/{batch_id}",
        headers={"Authorization": f"Bearer {expert_token}"},
    )
    assert detail.status_code == 200
    assert detail.json()["identification"]["imageUrl"].endswith(".jpg")
    assert detail.json()["identification"]["confidence"] == 0.42

    missing_remarks = client.post(
        f"/api/v1/expert/reviews/{batch_id}/decision",
        headers={"Authorization": f"Bearer {expert_token}"},
        json={"decision": "APPROVE", "notes": ""},
    )
    assert missing_remarks.status_code == 422
    admin_decision = client.post(
        f"/api/v1/expert/reviews/{batch_id}/decision",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"decision": "APPROVE", "notes": "Admin should not decide expert review."},
    )
    assert admin_decision.status_code == 403

    approved = client.post(
        f"/api/v1/expert/reviews/{batch_id}/decision",
        headers={"Authorization": f"Bearer {expert_token}"},
        json={"decision": "APPROVE", "notes": "Expert confirms the plant identification."},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "READY_FOR_TRANSFER"
    after = db["batches"].find_one({"batchId": batch_id})
    assert after["currentOwner"] == collector["participantId"]
    assert after["verificationRecords"][-1]["verifiedBy"] == expert["participantId"]
    assert after["verificationRecords"][-1]["decision"] == "APPROVE"
    assert after["expertReviewRequired"] is False
    expert_event = after["history"][-1]
    assert expert_event["type"] == "EXPERT_VERIFIED"
    assert expert_event["fromStatus"] == "PENDING_EXPERT_REVIEW"
    assert expert_event["toStatus"] == "READY_FOR_TRANSFER"
    assert expert_event["fromCustodian"] == collector["participantId"]
    assert expert_event["toCustodian"] == collector["participantId"]


def test_concurrent_acceptance_only_transfers_custody_once(create_test_batch):
    collector_token, collector = sign_in("COLLECTOR")
    wholesaler_token, wholesaler = sign_in("WHOLESALER")
    batch_id, _ = create_test_batch(collector_token, collector)
    transfer_id = send_transfer(batch_id, collector_token, wholesaler)

    def accept_once():
        return accept_transfer(transfer_id, wholesaler_token).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: accept_once(), range(2)))

    assert responses.count(200) == 1
    assert all(status in (200, 400, 409) for status in responses)
    batch = db["batches"].find_one({"batchId": batch_id})
    assert batch["currentOwner"] == wholesaler["participantId"]
    assert len([
        record for record in batch["verificationRecords"]
        if record.get("transferId") == transfer_id
    ]) == 1


def test_concurrent_transfer_requests_reserve_batch_once(create_test_batch):
    collector_token, collector = sign_in("COLLECTOR")
    _, wholesaler = sign_in("WHOLESALER")
    batch_id, _ = create_test_batch(collector_token, collector)

    def request_transfer():
        return client.post(
            f"/api/v1/batches/{batch_id}/transfer",
            headers={"Authorization": f"Bearer {collector_token}"},
            json={"recipientId": wholesaler["participantId"], "note": "Concurrent request test"},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: request_transfer(), range(2)))

    assert sum(response.status_code == 200 for response in responses) == 1
    assert all(response.status_code in (200, 400, 409) for response in responses)
    batch = db["batches"].find_one({"batchId": batch_id})
    assert batch["status"] == "TRANSFER_PENDING"
    assert batch["currentOwner"] == collector["participantId"]
    assert db["transfers"].count_documents({"batchId": batch_id, "status": "PENDING"}) == 1


def test_invalid_confidence_requires_expert_review(create_test_batch):
    collector_token, collector = sign_in("COLLECTOR")
    batch_id, batch = create_test_batch(collector_token, collector, confidence=1.2)

    assert batch["status"] == "PENDING_EXPERT_REVIEW"
    stored = db["batches"].find_one({"batchId": batch_id})
    assert "LOW_CONFIDENCE" in stored["expertReviewReasons"]
