from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy import text

from core.config import settings
from db.database import engine
from routers import (
    auth,
    user,
    role,
    branch,
    author,
    category,
    book,
    book_copy,
    borrowing,
    dashboard,
)
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from core.exception_handlers import (
    http_exception_handler,
    validation_exception_handler,
    general_exception_handler,
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    yield

    await engine.dispose()


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan)

app.add_exception_handler(HTTPException, http_exception_handler)

app.add_exception_handler(RequestValidationError, validation_exception_handler)

app.add_exception_handler(Exception, general_exception_handler)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router, prefix="/api/v1")
app.include_router(
    user.router,
    prefix="/api/v1",
)

app.include_router(
    role.router,
    prefix="/api/v1",
)

app.include_router(
    branch.router,
    prefix="/api/v1",
)

app.include_router(
    author.router,
    prefix="/api/v1",
)

app.include_router(
    category.router,
    prefix="/api/v1",
)

app.include_router(
    book.router,
    prefix="/api/v1",
)

app.include_router(
    book_copy.router,
    prefix="/api/v1",
)

app.include_router(
    borrowing.router,
    prefix="/api/v1",
)
app.include_router(
    dashboard.router,
    prefix="/api/v1",
)


@app.get("/")
async def root():
    return {"message": "BookWorm API is running"}


@app.get("/health/db")
async def database_health():

    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))

    return {"database": "connected"}
