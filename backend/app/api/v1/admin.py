from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_role
from app.models.user import UserRole
from app.schemas.admin import AdminIpLocationsResponse, AdminUserBanRequest, AdminUserBanResponse, AdminUserGetResponse
from app.services.admin_service import admin_ban_user, admin_change_right_user, admin_get_ip_locations, admin_get_users

router = APIRouter(dependencies=[Depends(require_role(UserRole.admin))])


@router.post("/users/{target_user_id}/ban", response_model=AdminUserBanResponse, status_code=201)
def ban_user(body: AdminUserBanRequest, target_user_id: str, db: DbSession) -> AdminUserBanResponse:
    """Ban user by id with reason/message and optional duration metadata."""
    admin_ban_user(db=db, target_user_id=target_user_id, reason=body.ban_reason, message=body.message, time_ban=body.time_ban, is_ban=True)
    return AdminUserBanResponse(status="success", message="User banned successfully")


@router.post("/users/{target_user_id}/unban", response_model=AdminUserBanResponse, status_code=201)
def unban_user(body: AdminUserBanRequest, target_user_id: str, db: DbSession) -> AdminUserBanResponse:
    """Remove user ban by id."""
    admin_ban_user(db=db, target_user_id=target_user_id, reason=body.ban_reason, message=body.message, time_ban=body.time_ban, is_ban=False)
    return AdminUserBanResponse(status="success", message="User unbanned successfully")


@router.post("/users/{target_user_id}/change_right", response_model=AdminUserBanResponse, status_code=201)
def change_user_right(body: AdminUserBanRequest, target_user_id: str, db: DbSession) -> AdminUserBanResponse:
    """Change user role/rights for target user."""
    admin_change_right_user(db=db, target_user_id=target_user_id, reason=body.ban_reason, message=body.message)
    return AdminUserBanResponse(status="success", message="User banned successfully")


@router.get("/users", response_model=AdminUserGetResponse, status_code=200)
def get_users(db: DbSession) -> AdminUserGetResponse:
    """List users visible to admin account."""
    users = admin_get_users(db=db)
    return AdminUserGetResponse(users=users)


@router.get("/ip-locations", response_model=AdminIpLocationsResponse, status_code=200)
def get_ip_locations(db: DbSession) -> AdminIpLocationsResponse:
    """List stored user IPs with map coordinates for the admin dashboard."""
    locations = admin_get_ip_locations(db=db)
    return AdminIpLocationsResponse(locations=locations)
