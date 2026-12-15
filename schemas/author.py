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


class AuthorCreate(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=150,
    )

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )


class AuthorUpdate(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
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


class AuthorResponse(MasterDataResponse):
    pass


class AuthorDetailResponse(MasterDataDetailResponse):
    pass
