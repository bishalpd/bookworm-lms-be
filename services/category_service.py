from models.category import Category

from schemas.category import CategoryResponse

from services.master_data_service import (
    MasterDataService,
)

category_service = MasterDataService(
    model=Category,
    response_schema=CategoryResponse,
    resource_name="Category",
    unique_name=True,
)
