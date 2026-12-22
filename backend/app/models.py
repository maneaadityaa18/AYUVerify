from enum import Enum
from typing import Annotated, Optional
from pydantic import BaseModel, Field, GetCoreSchemaHandler
from pydantic_core import core_schema
from email_validator import validate_email, EmailNotValidError


class _LenientEmailType:
    """Email type that validates syntax but skips deliverability checks."""

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type: type, handler: GetCoreSchemaHandler):
        return core_schema.no_info_plain_validator_function(
            cls._validate,
            serialization=core_schema.to_string_ser_schema(),
        )

    @classmethod
    def _validate(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Email must be a string")
        try:
            # check_deliverability=False skips DNS; test_environment=True allows
            # reserved TLDs such as .test and .example used in automated tests.
            info = validate_email(
                value,
                check_deliverability=False,
                test_environment=True,
            )
            return info.normalized
        except EmailNotValidError as exc:
            raise ValueError(str(exc)) from exc


LenientEmail = Annotated[str, _LenientEmailType]

class RoleEnum(str, Enum):
    COLLECTOR = "COLLECTOR"
    WHOLESALER = "WHOLESALER"
    DISTRIBUTOR = "DISTRIBUTOR"
    MANUFACTURER = "MANUFACTURER"
    EXPERT = "EXPERT"
    ADMIN = "ADMIN"

class UserRegister(BaseModel):
    name: str = Field(..., min_length=2)
    email: LenientEmail
    password: str = Field(..., min_length=8)
    role: RoleEnum = Field(...)
    organizationName: str = Field(..., min_length=2)
    location: str = Field(..., min_length=2)

class UserLogin(BaseModel):
    email: LenientEmail
    password: str

class UserResponse(BaseModel):
    participantId: str
    name: str
    email: LenientEmail
    role: str
    organizationName: str
    location: str

class TokenResponse(BaseModel):
    accessToken: str
    tokenType: str
    user: UserResponse

class BatchCreate(BaseModel):
    identificationId: str
    materialId: str
    sourceLocation: str
    notes: Optional[str] = ""

class BatchVerify(BaseModel):
    visualIntegrity: bool
    weightMatch: bool
    sealCheck: bool
    comments: Optional[str] = ""

class TransferAcceptance(BaseModel):
    visualIntegrity: bool
    weightMatch: bool
    sealCheck: bool
    remarks: str = Field(..., min_length=5, max_length=1000)

class IssueReport(BaseModel):
    reason: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=5, max_length=1000)

class ExpertDecision(BaseModel):
    decision: str = Field(..., pattern="^(APPROVE|REJECT)$")
    notes: str = Field(..., min_length=5, max_length=1000)

class TransferCreate(BaseModel):
    recipientId: str
    note: Optional[str] = ""

class TransferReject(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)
