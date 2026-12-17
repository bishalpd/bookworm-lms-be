from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from schemas.user import UserCreatorResponse


def normalize_isbn(value: str | None) -> str | None:

    if value is None:
        return None

    isbn = value.replace("-", "").replace(" ", "").upper()

    if len(isbn) == 10:

        if not (
            isbn[:9].isascii() and isbn[:9].isdigit() and isbn[-1] in "0123456789X"
        ):
            raise ValueError("Invalid ISBN-10")

        digits = [10 if char == "X" else int(char) for char in isbn]

        checksum = sum((10 - i) * digit for i, digit in enumerate(digits))

        if checksum % 11 != 0:
            raise ValueError("Invalid ISBN-10 checksum")

        # Convert ISBN-10 to ISBN-13
        prefix = "978" + isbn[:9]

        checksum = sum(
            int(char) * (1 if i % 2 == 0 else 3) for i, char in enumerate(prefix)
        )

        return prefix + str((10 - checksum % 10) % 10)

    if len(isbn) == 13:

        if not (isbn.isascii() and isbn.isdigit() and isbn.startswith(("978", "979"))):
            raise ValueError("Invalid ISBN-13")

        checksum = sum(
            int(char) * (1 if i % 2 == 0 else 3) for i, char in enumerate(isbn)
        )

        if checksum % 10 != 0:
            raise ValueError("Invalid ISBN-13 checksum")

        return isbn

    raise ValueError("ISBN must contain 10 or 13 characters")


class BookCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str = Field(
        min_length=1,
        max_length=255,
    )

    author_id: int = Field(gt=0)

    category_id: int = Field(gt=0)

    language: str = Field(
        min_length=2,
        max_length=50,
    )

    description: str | None = Field(
        default=None,
        max_length=10000,
    )

    isbn: str | None = None

    publication_year: int | None = Field(
        default=None,
        ge=1,
        le=datetime.now().year + 1,
    )

    publisher: str | None = Field(
        default=None,
        max_length=150,
    )

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, value):
        return normalize_isbn(value)


class BookUpdate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )

    author_id: int | None = Field(
        default=None,
        gt=0,
    )

    category_id: int | None = Field(
        default=None,
        gt=0,
    )

    language: str | None = Field(
        default=None,
        min_length=2,
        max_length=50,
    )

    description: str | None = Field(
        default=None,
        max_length=10000,
    )

    isbn: str | None = None

    publication_year: int | None = Field(
        default=None,
        ge=1,
        le=datetime.now().year + 1,
    )

    publisher: str | None = Field(
        default=None,
        max_length=150,
    )

    @field_validator(
        "name",
        "author_id",
        "category_id",
        "language",
        mode="before",
    )
    @classmethod
    def reject_explicit_null(cls, value):

        if value is None:
            raise ValueError("Field cannot be null")

        return value

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, value):
        return normalize_isbn(value)


class BookAuthorResponse(BaseModel):

    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class BookCategoryResponse(BaseModel):

    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class BookResponse(BaseModel):

    id: int
    name: str

    author_id: int
    category_id: int

    author: BookAuthorResponse
    category: BookCategoryResponse

    language: str
    description: str | None = None
    isbn: str | None = None
    publication_year: int | None = None
    publisher: str | None = None

    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BookListResponse(BookResponse):

    total_quantity: int = 0
    available_quantity: int = 0
    borrowed_quantity: int = 0
    damaged_quantity: int = 0
    lost_quantity: int = 0
    withdrawn_quantity: int = 0
    is_available: bool = False


class BookDetailResponse(BookResponse):

    created_by: int | None = None

    creator: UserCreatorResponse | None = None


class BookStatusUpdate(BaseModel):

    is_active: bool

    model_config = ConfigDict(extra="forbid")
