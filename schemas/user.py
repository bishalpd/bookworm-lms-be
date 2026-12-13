from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator


class RoleResponse(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)

    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")

    email: EmailStr

    password: str = Field(min_length=8, max_length=128)


class AdminUserCreate(UserCreate):
    pass


class UserUpdate(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
    )

    username: str | None = Field(
        default=None,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_]+$",
    )

    email: EmailStr | None = None

    password: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator(
        "name",
        "username",
        "email",
        "password",
        mode="before",
    )
    @classmethod
    def reject_explicit_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserCreatorResponse(BaseModel):

    id: int
    name: str
    role: RoleResponse

    model_config = ConfigDict(from_attributes=True)


class RoleResponse(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class UserResponse(BaseModel):
    id: int
    name: str
    username: str
    email: EmailStr
    role: RoleResponse
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserDetailResponse(UserResponse):

    creator: UserCreatorResponse | None = None
    updated_at: datetime
