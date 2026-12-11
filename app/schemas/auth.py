from typing import Literal
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

RegistrationRole = Literal["EMPLOYEE", "ADMIN", "MANAGER", "HR", "PROJECT_COORDINATOR"]


class UserRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(
        min_length=1,
        max_length=50,
        pattern=r"^[A-Za-z ]+$",
        json_schema_extra={"example": "Rahul Kumar"},
    )
    email: EmailStr
    password: str = Field(min_length=8)
    role: RegistrationRole = Field(
        default="EMPLOYEE",
        description="Only a Super Admin can register an account with another role.",
    )


class UserAccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str | None = Field(default=None, min_length=1, max_length=50)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8)
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one account field must be provided")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Account fields cannot be null")
        return self


class UserLogin(BaseModel):
    email: str = Field(
        min_length=1,
        max_length=100,
        description="Email address or username",
    )
    password: str

    @field_validator("email")
    @classmethod
    def strip_login_identifier(cls, value: str) -> str:
        return value.strip()


class UserRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal[
        "EMPLOYEE", "ADMIN", "SUPER_ADMIN", "MANAGER", "HR", "PROJECT_COORDINATOR"
    ]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: EmailStr
    role: str


class Token(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str


class TokenData(BaseModel):
    email: EmailStr | None = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(
        min_length=20,
        description="Refresh token received from the login response",
        json_schema_extra={
            "example": "<refresh-token-from-login-response>",
        },
    )


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=20)
    
class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: int = Field(gt=0)
    token: str = Field(
        min_length=20,
        description="Password reset JWT received in the email link",
        json_schema_extra={
            "example": "<password-reset-token-from-email-link>",
        },
    )
    password: str = Field(min_length=8)
