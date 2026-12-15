from datetime import datetime

from pydantic import BaseModel, ConfigDict

from schemas.user import UserCreatorResponse


class MasterDataResponse(BaseModel):

    id: int
    name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MasterDataDetailResponse(MasterDataResponse):

    created_by: int | None = None
    creator: UserCreatorResponse | None = None


class MasterDataStatusUpdate(BaseModel):

    is_active: bool

    model_config = ConfigDict(extra="forbid")
