from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_role
from app.models.user import UserRole
from app.schemas.admin import (
    AdminIncidentsResponse,
    AdminIpLocationsResponse,
    AdminUserBanRequest,
    AdminUserBanResponse,
    AdminUserDeleteResponse,
    AdminUserGetResponse,
    AdminUserSessionsRevokeResponse,
    AdminApiKeyDeleteResponse,
    AdminApiKeysResponse,
    AdminApiKeyOut,
)

from app.services.admin_service import (
    admin_ban_user,
    admin_change_right_user,
    admin_delete_user,
    admin_get_incidents,
    admin_get_ip_locations,
    admin_get_users,
    admin_revoke_user_sessions,
    admin_delete_api_key,
    admin_get_api_keys,
)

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


@router.delete("/users/{target_user_id}", response_model=AdminUserDeleteResponse, status_code=200)
def delete_user(target_user_id: str, db: DbSession) -> AdminUserDeleteResponse:
    """Delete user account by id."""
    admin_delete_user(db=db, target_user_id=target_user_id)
    return AdminUserDeleteResponse(status="success", message="User deleted successfully")


@router.get("/users", response_model=AdminUserGetResponse, status_code=200)
def get_users(db: DbSession) -> AdminUserGetResponse:
    """List users visible to admin account."""
    users = admin_get_users(db=db)
    return AdminUserGetResponse(users=users)


@router.post("/users/{target_user_id}/sessions/revoke", response_model=AdminUserSessionsRevokeResponse, status_code=200)
def revoke_user_sessions(target_user_id: str, db: DbSession) -> AdminUserSessionsRevokeResponse:
    """Revoke all active sessions for target user."""
    revoked_sessions_count = admin_revoke_user_sessions(db=db, target_user_id=target_user_id)
    return AdminUserSessionsRevokeResponse(
        status="success",
        message="User sessions revoked successfully",
        revoked_sessions_count=revoked_sessions_count,
    )


@router.get("/ip-locations", response_model=AdminIpLocationsResponse, status_code=200)
def get_ip_locations(db: DbSession) -> AdminIpLocationsResponse:
    """List stored user IPs with map coordinates for the admin dashboard."""
    locations = admin_get_ip_locations(db=db)
    return AdminIpLocationsResponse(locations=locations)


@router.get("/incidents", response_model=AdminIncidentsResponse, status_code=200)
def get_admin_incidents(
    db: DbSession,
    user_id: str | None = Query(default=None),
    incident_type: str | None = Query(default=None),
    notification_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> AdminIncidentsResponse:
    """List incidents for the admin panel with optional filters."""
    incidents = admin_get_incidents(
        db=db,
        user_id=user_id,
        incident_type=incident_type,
        notification_type=notification_type,
        limit=limit,
    )
    return AdminIncidentsResponse(incidents=incidents)

@router.get("/api-keys", response_model=AdminApiKeysResponse, status_code=200)
def get_api_keys(db: DbSession) -> AdminApiKeysResponse:
    """List all API keys registered in the system."""
    keys = admin_get_api_keys(db=db)
    return AdminApiKeysResponse(api_keys=keys)

@router.delete("/api-keys/{key_id}", response_model=AdminApiKeyDeleteResponse, status_code=200)
def delete_api_key(key_id: str, db: DbSession) -> AdminApiKeyDeleteResponse:
    """Delete (revoke) an API key by its ID."""
    admin_delete_api_key(db=db, key_id=key_id)
    return AdminApiKeyDeleteResponse(status="success", message="API key deleted successfully")
