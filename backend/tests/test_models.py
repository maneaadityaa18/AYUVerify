import pytest
from pydantic import ValidationError
from backend.app.models import UserRegister, UserLogin, BatchCreate, BatchVerify, IssueReport, ExpertDecision

def test_user_register_model_validation():
    valid_data = {
        "name": "Botanist Ramesh",
        "email": "ramesh@ayurverify.com",
        "password": "ValidPassword123!",
        "role": "COLLECTOR",
        "organizationName": "Ayur Herbals",
        "location": "Patan"
    }
    user = UserRegister(**valid_data)
    assert user.role == "COLLECTOR"
    assert user.email == "ramesh@ayurverify.com"

def test_user_register_invalid_role():
    invalid_data = {
        "name": "Invalid Role User",
        "email": "invalid@ayurverify.com",
        "password": "ValidPassword123!",
        "role": "SUPERUSER",
        "organizationName": "Ayur Herbals",
        "location": "Patan"
    }
    with pytest.raises(ValidationError):
        UserRegister(**invalid_data)

def test_user_register_short_password():
    invalid_data = {
        "name": "Short Pass User",
        "email": "short@ayurverify.com",
        "password": "123",
        "role": "COLLECTOR",
        "organizationName": "Ayur Herbals",
        "location": "Patan"
    }
    with pytest.raises(ValidationError):
        UserRegister(**invalid_data)

def test_expert_decision_model():
    valid = ExpertDecision(decision="APPROVE", notes="Morphology conforms with Aloevera")
    assert valid.decision == "APPROVE"

    with pytest.raises(ValidationError):
        ExpertDecision(decision="MAYBE", notes="Not sure")

def test_batch_verify_model():
    verify = BatchVerify(visualIntegrity=True, weightMatch=True, sealCheck=True, comments="Passed")
    assert verify.visualIntegrity is True
    assert verify.weightMatch is True
