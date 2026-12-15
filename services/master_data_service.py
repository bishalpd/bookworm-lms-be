from typing import Generic, TypeVar, Literal

from fastapi import HTTPException, status

from pydantic import BaseModel

from sqlalchemy import select, or_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from models.author import Author
from models.category import Category
from models.user import User

from utils.pagination import paginate

ModelT = TypeVar("ModelT", Author, Category)
SchemaT = TypeVar("SchemaT", bound=BaseModel)


class MasterDataService(Generic[ModelT, SchemaT]):

    def __init__(
        self,
        model: type[ModelT],
        response_schema: type[SchemaT],
        resource_name: str,
        unique_name: bool = False,
    ):

        self.model = model
        self.response_schema = response_schema
        self.resource_name = resource_name
        self.unique_name = unique_name

    async def get_or_404(
        self,
        resource_id: int,
        db: AsyncSession,
        active_only: bool = False,
    ) -> ModelT:

        query = (
            select(self.model)
            .options(selectinload(self.model.creator).selectinload(User.role))
            .where(self.model.id == resource_id)
        )

        if active_only:
            query = query.where(self.model.is_active.is_(True))

        resource = await db.scalar(query)

        if resource is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{self.resource_name} not found",
            )

        return resource

    async def check_duplicate(
        self,
        name: str,
        db: AsyncSession,
        exclude_id: int | None = None,
    ):

        if not self.unique_name:
            return

        query = select(self.model.id).where(func.lower(self.model.name) == name.lower())

        if exclude_id is not None:
            query = query.where(self.model.id != exclude_id)

        existing_id = await db.scalar(query.limit(1))

        if existing_id is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{self.resource_name} name already exists",
            )

    async def commit_changes(
        self,
        db: AsyncSession,
    ):

        try:
            await db.commit()

        except IntegrityError:
            await db.rollback()

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{self.resource_name} data conflicts with an existing record",
            )

    async def get_all(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 10,
        search: str | None = None,
        is_active: bool | None = True,
        sort_by: Literal["id", "name", "created_at"] = "name",
        sort_order: Literal["asc", "desc"] = "asc",
    ):

        query = select(self.model)

        if search and search.strip():

            search = search.strip()

            escaped_search = (
                search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )

            conditions = [
                self.model.name.ilike(
                    f"%{escaped_search}%",
                    escape="\\",
                )
            ]

            if search.isascii() and search.isdigit() and len(search) <= 10:
                numeric_id = int(search)

                if numeric_id <= 2147483647:
                    conditions.append(self.model.id == numeric_id)

            query = query.where(or_(*conditions))

        if is_active is not None:
            query = query.where(self.model.is_active == is_active)

        sort_columns = {
            "id": self.model.id,
            "name": self.model.name,
            "created_at": self.model.created_at,
        }

        sort_column = sort_columns[sort_by]

        if sort_order == "asc":
            query = query.order_by(
                sort_column.asc(),
                self.model.id.asc(),
            )
        else:
            query = query.order_by(
                sort_column.desc(),
                self.model.id.desc(),
            )

        return await paginate(
            db=db,
            query=query,
            schema=self.response_schema,
            page=page,
            page_size=page_size,
        )

    async def create(
        self,
        data: BaseModel,
        current_user: User,
        db: AsyncSession,
    ) -> ModelT:

        create_data = data.model_dump()

        await self.check_duplicate(
            name=create_data["name"],
            db=db,
        )

        resource = self.model(
            **create_data,
            is_active=True,
            created_by=current_user.id,
        )

        db.add(resource)

        await self.commit_changes(db)
        await db.refresh(resource)

        return await self.get_or_404(
            resource_id=resource.id,
            db=db,
        )

    async def update(
        self,
        resource_id: int,
        data: BaseModel,
        db: AsyncSession,
    ) -> ModelT:

        resource = await self.get_or_404(
            resource_id=resource_id,
            db=db,
        )

        update_data = data.model_dump(exclude_unset=True)

        if not update_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No fields provided for update",
            )

        if "name" in update_data:

            await self.check_duplicate(
                name=update_data["name"],
                db=db,
                exclude_id=resource.id,
            )

        for field, value in update_data.items():
            setattr(resource, field, value)

        await self.commit_changes(db)
        await db.refresh(resource)

        return await self.get_or_404(
            resource_id=resource.id,
            db=db,
        )

    async def update_status(
        self,
        resource_id: int,
        is_active: bool,
        db: AsyncSession,
    ) -> ModelT:

        resource = await self.get_or_404(
            resource_id=resource_id,
            db=db,
        )

        resource.is_active = is_active

        await self.commit_changes(db)
        await db.refresh(resource)

        return await self.get_or_404(
            resource_id=resource.id,
            db=db,
        )

    async def delete(
        self,
        resource_id: int,
        db: AsyncSession,
    ) -> None:

        await self.update_status(
            resource_id=resource_id,
            is_active=False,
            db=db,
        )
