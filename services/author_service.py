from models.author import Author

from schemas.author import AuthorResponse

from services.master_data_service import (
    MasterDataService,
)

author_service = MasterDataService(
    model=Author,
    response_schema=AuthorResponse,
    resource_name="Author",
    unique_name=False,
)
