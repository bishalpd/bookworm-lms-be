from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator,
)

from schemas.user import UserCreatorResponse


class BranchBase(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str = Field(
        min_length=2,
        max_length=150,
    )

    contact_no: str = Field(
        min_length=5,
        max_length=30,
        pattern=r"^\+?[0-9\s()\-]+$",
    )

    location: str = Field(
        min_length=2,
        max_length=255,
    )


class BranchCreate(BranchBase):
    pass


class BranchUpdate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
    )

    contact_no: str | None = Field(
        default=None,
        min_length=5,
        max_length=30,
        pattern=r"^\+?[0-9\s()\-]+$",
    )

    location: str | None = Field(
        default=None,
        min_length=2,
        max_length=255,
    )

    @field_validator(
        "name",
        "contact_no",
        "location",
        mode="before",
    )
    @classmethod
    def reject_explicit_null(cls, value):

        if value is None:
            raise ValueError("Field cannot be null")

        return value


class BranchStatusUpdate(BaseModel):

    is_active: bool

    model_config = ConfigDict(extra="forbid")


class BranchResponse(BaseModel):

    id: int
    name: str
    contact_no: str
    location: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BranchDetailResponse(BranchResponse):

    created_by: int | None = None

    creator: UserCreatorResponse | None = None
