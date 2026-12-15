from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from schemas.master_data import (
    MasterDataResponse,
    MasterDataDetailResponse,
)


class CategoryCreate(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=100,
    )

    description: str | None = Field(
        default=None,
        max_length=500,
    )

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )


class CategoryUpdate(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
    )

    description: str | None = Field(
        default=None,
        max_length=500,
    )

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    @field_validator("name", mode="before")
    @classmethod
    def reject_null(cls, value):

        if value is None:
            raise ValueError("Name cannot be null")

        return value


class CategoryResponse(MasterDataResponse):

    description: str | None = None


class CategoryDetailResponse(MasterDataDetailResponse):

    description: str | None = None
