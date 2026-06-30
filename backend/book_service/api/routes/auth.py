"""Auth routes for login, register, and token refresh."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from book_service.auth.jwt import create_access_token
from book_service.auth.middleware import (
    check_account_lock,
    get_current_user,
    record_failed_attempt,
    require_role,
    reset_login_attempts,
)
from book_service.auth.password import hash_password, verify_password
from book_service.db.session import get_db_session
from book_service.models.user import User
from book_service.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RefreshResponse,
    RegisterRequest,
    UserResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
) -> LoginResponse:
    """Authenticate user and return JWT token.

    - Check account lockout via Redis
    - Validate credentials against database
    - Return JWT on success, record failed attempt on failure
    """
    # Check if the account is locked (raises 429 if locked)
    await check_account_lock(request.email)

    # Query user by email
    stmt = select(User).where(User.email == request.email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    # If user not found OR password invalid → generic 401
    if user is None or not verify_password(request.password, user.password_hash):
        await record_failed_attempt(request.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    # Check if user is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    # Successful login — reset failed attempts and issue token
    await reset_login_attempts(request.email)
    token = create_access_token(user_id=str(user.id), role=user.role)

    return LoginResponse(access_token=token)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    request: RegisterRequest,
    current_user: dict = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db_session),
) -> UserResponse:
    """Register a new user (admin-only).

    - Validate request data (email format, password min 8, name 1-100, role valid)
    - Check for duplicate email → 409
    - Hash password, create user, return user without password_hash
    """
    # Check for duplicate email
    stmt = select(User).where(User.email == request.email)
    result = await db.execute(stmt)
    existing_user = result.scalar_one_or_none()

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    # Create new user
    new_user = User(
        email=request.email,
        password_hash=hash_password(request.password),
        name=request.name,
        role=request.role,
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return UserResponse.model_validate(new_user)


@router.post("/refresh", response_model=RefreshResponse)
async def refresh(
    current_user: dict = Depends(get_current_user),
) -> RefreshResponse:
    """Refresh JWT token.

    - Requires a valid, non-expired token
    - Issues a new token with same user_id and role, new expiration
    """
    new_token = create_access_token(
        user_id=current_user["user_id"],
        role=current_user["role"],
    )

    return RefreshResponse(access_token=new_token)
