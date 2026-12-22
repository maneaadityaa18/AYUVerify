import os
import pytest
from io import BytesIO
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def get_auth_token(email: str = "collector@ayurverify.com", password: str = "Password123!"):
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login_res.status_code == 200
    return login_res.json()["accessToken"]

def test_prediction_rejects_unauthenticated():
    response = client.post("/api/v1/predictions")
    assert response.status_code in [401, 403]

def test_prediction_rejects_empty_file():
    token = get_auth_token()
    files = {"image": ("empty.jpg", b"", "image/jpeg")}
    response = client.post(
        "/api/v1/predictions",
        headers={"Authorization": f"Bearer {token}"},
        files=files
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()

def test_prediction_rejects_unsupported_extension():
    token = get_auth_token()
    files = {"image": ("malicious.exe", b"not_an_image_bytes", "application/octet-stream")}
    response = client.post(
        "/api/v1/predictions",
        headers={"Authorization": f"Bearer {token}"},
        files=files
    )
    assert response.status_code == 400
    assert "raw image" in response.json()["detail"].lower() or "unsupported" in response.json()["detail"].lower()

def test_prediction_rejects_corrupt_image():
    token = get_auth_token()
    # Random text with image/jpeg mime header but corrupt payload
    files = {"image": ("corrupted.jpg", b"RIFF\x00\x00\x00\x00WEBPVP8X\x00\x00\x00", "image/jpeg")}
    response = client.post(
        "/api/v1/predictions",
        headers={"Authorization": f"Bearer {token}"},
        files=files
    )
    assert response.status_code == 400
    assert "corrupt" in response.json()["detail"].lower()

def test_prediction_rejects_oversized_file():
    token = get_auth_token()
    # 11 MB payload exceeding the 10 MB limit
    oversized_data = b"0" * (11 * 1024 * 1024)
    files = {"image": ("large.jpg", oversized_data, "image/jpeg")}
    response = client.post(
        "/api/v1/predictions",
        headers={"Authorization": f"Bearer {token}"},
        files=files
    )
    assert response.status_code == 413
    assert "exceeds maximum permitted size" in response.json()["detail"].lower()

def test_prediction_history_user_isolation():
    collector_token = get_auth_token("collector@ayurverify.com")
    wholesaler_token = get_auth_token("wholesaler@ayurverify.com")
    admin_token = get_auth_token("admin@ayurverify.com")
    collector_id = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {collector_token}"},
    ).json()["participantId"]
    wholesaler_id = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {wholesaler_token}"},
    ).json()["participantId"]

    # Collector history
    col_res = client.get(
        "/api/v1/predictions/history",
        headers={"Authorization": f"Bearer {collector_token}"}
    )
    assert col_res.status_code == 200
    col_records = col_res.json()
    assert isinstance(col_records, list)
    for r in col_records:
        assert r["userId"] == collector_id

    # Wholesaler history
    who_res = client.get(
        "/api/v1/predictions/history",
        headers={"Authorization": f"Bearer {wholesaler_token}"}
    )
    assert who_res.status_code == 200
    who_records = who_res.json()
    assert isinstance(who_records, list)
    for r in who_records:
        assert r["userId"] == wholesaler_id

    # Admin history (receives all records across the network)
    admin_res = client.get(
        "/api/v1/predictions/history",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert admin_res.status_code == 200
    admin_records = admin_res.json()
    assert isinstance(admin_records, list)
