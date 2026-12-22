from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.database import get_db
from src.core.errors import forbidden, unauthorized
from src.core.rbac import Permission, has_permission
from src.core.security import hash_token
from src.models import AuthSession, Membership, Organization, User


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: AuthSession
    organization: Organization | None
    role: str | None

    @property
    def org_id(self) -> str:
        if not self.organization:
            raise forbidden("No active organization workspace selected.")
        return self.organization.id


async def get_current_context(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthContext:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            raw_token = auth_header.removeprefix("Bearer ").strip()
    if not raw_token:
        raise unauthorized()

    token_h = hash_token(raw_token)
    now = datetime.now(UTC)

    stmt = select(AuthSession).where(
        AuthSession.token_hash == token_h,
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > now,
    )
    sess = (await db.execute(stmt)).scalar_one_or_none()
    if not sess:
        raise unauthorized("Session expired or revoked.")

    user = (await db.execute(select(User).where(User.id == sess.user_id))).scalar_one_or_none()
    if not user or user.status != "active":
        raise unauthorized("User account inactive.")

    org: Organization | None = None
    role: str | None = None
    if sess.active_organization_id:
        mem = (
            await db.execute(
                select(Membership).where(
                    Membership.user_id == user.id,
                    Membership.organization_id == sess.active_organization_id,
                )
            )
        ).scalar_one_or_none()
        if mem:
            org = (
                await db.execute(
                    select(Organization).where(Organization.id == mem.organization_id)
                )
            ).scalar_one_or_none()
            role = mem.role

    return AuthContext(user=user, session=sess, organization=org, role=role)


def require_permission(permission: Permission) -> Callable:
    async def _checker(ctx: AuthContext = Depends(get_current_context)) -> AuthContext:
        if not ctx.organization or not ctx.role:
            raise forbidden("Please create or select an organization workspace first.")
        if not has_permission(ctx.role, permission):
            raise forbidden(f"Missing required permission: {permission.value}")
        return ctx

    return _checker
