# BookWorm Library Management — Backend

A REST API for a multi-branch library management system, built with FastAPI and PostgreSQL. The architecture follows the ITSM backend pattern, with asynchronous database sessions, Pydantic schemas, JWT authentication and a separate service layer.

## Technology stack

- Python 3.10+
- FastAPI and Uvicorn
- PostgreSQL and asyncpg
- SQLAlchemy 2.x (async ORM)
- Alembic (database migrations)
- Pydantic and Pydantic Settings
- PyJWT and Argon2 password hashing (pwdlib)
- pytest and HTTPX (planned testing)

## Project structure

```text
bookworm-backend/
├── alembic/
│   └── versions/
├── core/
│   ├── config.py
│   └── security.py
├── db/
│   ├── base.py
│   └── database.py
├── models/
│   ├── __init__.py
│   ├── role.py
│   └── user.py
├── schemas/
│   ├── auth.py
│   └── user.py
├── routers/
│   └── auth.py
├── services/
│   └── auth_service.py
├── dependencies/
│   └── auth.py
├── scripts/
│   └── seed_roles.py
├── tests/
│   ├── conftest.py
│   └── auth/
├── .env
├── .env.example
├── .gitignore
├── alembic.ini
├── requirements.txt
└── main.py
```

Add `__init__.py` files to Python packages. Routers act as controllers; services contain business logic; models describe database tables; schemas validate and serialize API data; dependencies provide database sessions and authorization.

## Getting started

Run commands from the backend project root. The following instructions assume PostgreSQL is installed and running and the proposed source files have been implemented.

### 1. Create a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

On Linux/macOS: `source .venv/bin/activate`.

### 2. Install dependencies

If `requirements.txt` already exists:

```bash
pip install -r requirements.txt
```

Otherwise:

```bash
pip install "fastapi[standard]" "sqlalchemy[asyncio]" asyncpg alembic pydantic-settings python-dotenv "pwdlib[argon2]" PyJWT python-multipart email-validator
pip freeze > requirements.txt
```

### 3. Create the database

Using pgAdmin or psql, connect to an existing PostgreSQL database and execute:

```sql
CREATE DATABASE bookworm_db;
```

### 4. Configure environment variables

Create `.env` in the project root. Use the following as `.env.example` as well, keeping real credentials out of version control.

```dotenv
APP_NAME=BookWorm API
APP_ENV=development
DB_HOST=localhost
DB_PORT=5432
DB_NAME=bookworm_db
DB_USER=postgres
DB_PASSWORD=replace_with_your_password
SECRET_KEY=replace_with_generated_secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Generate a JWT secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## How the database connection works

```mermaid
flowchart TD
    A[.env] --> B[core/config.py: Settings]
    B --> C[settings.DATABASE_URL]
    C --> D[db/database.py: async engine]
    D --> E[SessionLocal]
    E --> F[get_db dependency]
    F --> G[Router and service]
    G --> H[PostgreSQL via SQLAlchemy and asyncpg]
```

### Configuration — `core/config.py`

```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    APP_NAME: str = "BookWorm API"
    APP_ENV: str = "development"
    DB_HOST: str
    DB_PORT: int = 5432
    DB_NAME: str
    DB_USER: str
    DB_PASSWORD: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def DATABASE_URL(self) -> URL:
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.DB_USER,
            password=self.DB_PASSWORD,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )


settings = Settings()
```

`Settings()` loads and validates values from `.env` and environment variables. Environment variables take precedence over dotenv values. No separate `load_dotenv()` call is necessary. `URL.create()` safely handles special characters in credentials.

### Base model — `db/base.py`

```python
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

### Database session — `db/database.py`

```python
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    AsyncSession, async_sessionmaker, create_async_engine,
)
from core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_ENV == "development",
    pool_pre_ping=True,
)
SessionLocal = async_sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
```

The engine manages connections; a physical connection is normally opened on first use. FastAPI injects a request-scoped session through `Depends(get_db)`. Services must explicitly commit successful writes. The session is closed when the dependency finishes. Disable SQL echo in production to avoid logging sensitive query parameters.

### Test connectivity

Add this temporary endpoint to the existing FastAPI app in `main.py`:

```python
from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from db.database import get_db


@app.get("/test-db")
async def test_database(db: AsyncSession = Depends(get_db)):
    result = await db.execute(text("SELECT 1"))
    return {"database": "connected", "result": result.scalar()}
```

Remove or restrict this endpoint in production. Dispose of the engine in the application lifespan shutdown handler.

## Database migrations

Initialize Alembic only if it has not already been initialized:

```bash
alembic init -t async alembic
```

In `alembic/env.py`, import `settings`, `Base`, and `models`. Set `target_metadata = Base.metadata`. After `config = context.config`, configure the URL:

```python
config.set_main_option(
    "sqlalchemy.url",
    settings.DATABASE_URL.render_as_string(hide_password=False).replace("%", "%%"),
)
```

Import both `Role` and `User` in `models/__init__.py` so Alembic discovers them. Once the models exist:

```bash
alembic revision --autogenerate -m "create users and roles tables"
alembic upgrade head
python -m scripts.seed_roles
```

Review generated migrations before applying them. The role seeding script should insert `admin` and `member` idempotently. Do not combine automatic `create_all()` table creation with Alembic-managed migrations.

## Authentication (Phase 1)

The initial schema uses two tables:

| Table | Main fields |
| --- | --- |
| roles | id, name (unique), description |
| users | id, name, username (unique), email (unique), hashed_password, role_id, is_active, is_verified, created_by, created_at, updated_at |

One role can have many users. `users.role_id` references `roles.id`; `created_by` optionally references `users.id`.

| Method | Endpoint | Access |
| --- | --- | --- |
| POST | `/api/v1/auth/register` | Public (member only) |
| POST | `/api/v1/auth/login` | Public |
| GET | `/api/v1/auth/me` | Authenticated |
| POST | `/api/v1/auth/change-password` | Authenticated |

Registration accepts JSON:

```json
{
  "name": "John Doe",
  "username": "johndoe",
  "email": "john@example.com",
  "password": "ExamplePass123!"
}
```

Login uses `application/x-www-form-urlencoded` with `username` (email or username) and `password`, matching FastAPI's `OAuth2PasswordRequestForm`. The response contains `access_token` and `token_type`. Protected endpoints accept `Authorization: Bearer <access_token>`.

Passwords are hashed with Argon2. Public registration must never accept an administrator role. Response schemas must exclude password hashes. Role authorization should check the current database role. Administrator provisioning requires a separate secure workflow.

## Run the server

```bash
uvicorn main:app --reload
```

| Resource | URL |
| --- | --- |
| API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| Database test (if added) | http://localhost:8000/test-db |

For local Next.js integration, configure CORS for `http://localhost:3000`. The proposed frontend stores the returned JWT in a server-managed HttpOnly cookie and attaches it to backend requests server-side.

## Testing

```bash
pip install pytest pytest-asyncio pytest-cov httpx faker
pytest -v
```

Use a separate test database and override `get_db` in tests. Never run destructive test fixtures against the development or production database.

Test registration, duplicate email/username, login, incorrect credentials, inactive users, invalid/expired tokens, role restrictions and password changes.

## Development roadmap

- [ ] Database connection, models, migrations and role seeding
- [ ] Authentication and authorization
- [ ] User management
- [ ] Branch management
- [ ] Author and category management
- [ ] Book catalog
- [ ] Physical book copies and inventory
- [ ] Borrowing, partial returns and overdue tracking
- [ ] Admin and member dashboards
- [ ] Integration tests and deployment

The proposed full database contains nine tables: `roles`, `users`, `branches`, `authors`, `categories`, `books`, `book_copies`, `borrowings`, and `borrowing_items`. Return history is maintained in borrowing items rather than a separate returned-books table.

## Troubleshooting

| Error | Check |
| --- | --- |
| Settings validation error | `.env` exists in the working directory and required keys are present |
| Connection refused | PostgreSQL service, host and port |
| Password authentication failed | Database username and password |
| Database does not exist | Create `bookworm_db` first |
| Relation does not exist | Apply `alembic upgrade head` |
| Default member role not configured | Run the role seeding script |
| ModuleNotFoundError | Activate the virtual environment and run from the project root |

## Git and security

Ignore `.env`, `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.coverage` and `htmlcov/`. Commit `.env.example`, `requirements.txt` and Alembic migrations. Use HTTPS, restricted CORS origins, a least-privilege database account and login rate limiting before production deployment.

## Status and assumptions

This README documents the proposed architecture and setup, not verified repository contents. The local database connection and endpoints have not been tested. Email verification, password reset, refresh tokens, token revocation and invalidation after password changes are deferred. Login by email or username, the 30-minute access token lifetime and member-only public registration are proposed implementation decisions. Branch assignment, loan periods, limits and physical return approval require client confirmation.
