"""Borrow Service - Members API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from borrow_service.auth.middleware import require_role
from borrow_service.db.session import get_db_session
from borrow_service.schemas.member import (
    MemberCreate,
    MemberDetailResponse,
    MemberResponse,
    PaginatedMembersResponse,
)
from borrow_service.services.member_service import MemberService

router = APIRouter(prefix="/api/v1/members", tags=["members"])


@router.post("/", response_model=MemberResponse, status_code=201)
async def create_member(
    data: MemberCreate,
    current_user: dict = Depends(require_role("staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
) -> MemberResponse:
    """Create a new library member. Requires staff or admin role."""
    service = MemberService(db)
    member = await service.create_member(data)
    return member


@router.get("/", response_model=PaginatedMembersResponse)
async def list_members(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(require_role("staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedMembersResponse:
    """List members with pagination. Requires staff or admin role."""
    service = MemberService(db)
    items, total = await service.list_members(page, page_size)
    return PaginatedMembersResponse(
        items=items, total_count=total, page=page, page_size=page_size
    )


@router.get("/{member_id}", response_model=MemberDetailResponse)
async def get_member(
    member_id: str,
    current_user: dict = Depends(require_role("staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
) -> MemberDetailResponse:
    """Retrieve member details with active borrows and outstanding fines.

    Requires staff or admin role.
    """
    service = MemberService(db)
    member_detail = await service.get_member(member_id)
    return MemberDetailResponse(**member_detail)
