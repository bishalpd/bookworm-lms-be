from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from models.user import User

from schemas.user import UserCreate, UserResponse
from schemas.auth import TokenResponse, ChangePasswordRequest
from schemas.response import APIResponse

from services.auth_service import register_user, authenticate_user, change_password

from dependencies.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=APIResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
)
async def register(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    user = await register_user(user_data, db)

    return success_response(
        message="User registered successfully",
        status_code=status.HTTP_201_CREATED,
        data=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=APIResponse[TokenResponse])
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)
):
    token = await authenticate_user(form_data.username, form_data.password, db)

    return success_response(message="Login successful", data=token)


@router.get("/me", response_model=APIResponse[UserResponse])
async def get_me(current_user: User = Depends(get_current_user)):
    return success_response(
        message="User information retrieved successfully",
        data=UserResponse.model_validate(current_user),
    )


@router.post("/change-password", response_model=APIResponse[None])
async def update_password(
    password_data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await change_password(current_user, password_data, db)

    return success_response(message="Password changed successfully")
