from backend.app.config import settings
from backend.app.security import hash_password, verify_password, create_access_token, decode_access_token


def test_config_settings_defaults():
    assert settings.DATABASE_NAME == "ayurverify"
    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES > 0
    assert len(settings.JWT_SECRET) >= 32
    assert "http://localhost:5173" in settings.ALLOWED_ORIGINS

def test_password_hashing_and_verification():
    plain = "AyurVerifySecure2026!"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False

def test_jwt_token_lifecycle():
    payload = {"sub": "test_collector@ayurverify.com", "role": "COLLECTOR"}
    token = create_access_token(payload)
    assert isinstance(token, str)
    assert len(token) > 20

    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded.get("sub") == "test_collector@ayurverify.com"

def test_invalid_jwt_token():
    assert decode_access_token("invalid.corrupted.token") is None
