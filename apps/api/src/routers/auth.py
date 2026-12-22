import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.database import get_db
from src.core.deps import AuthContext, get_current_context, require_permission
from src.core.errors import bad_request, conflict, forbidden, unauthorized
from src.core.rbac import Permission, Role
from src.core.security import (
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from src.models import AuthSession, Membership, Organization, User
from src.timeline.service import record_audit

router = APIRouter(prefix="/auth", tags=["auth"])


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=150)
    organization_name: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class OrgCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    legal_name: str | None = Field(default=None, max_length=250)
    business_type: str | None = Field(default=None, max_length=100)
    gstin: str | None = Field(default=None, max_length=20)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    default_currency: str = Field(default="INR", min_length=3, max_length=3)
    fiscal_year_start_month: int = Field(default=4, ge=1, le=12)
    due_soon_window_days: int = Field(default=7, ge=1, le=60)


class OrgUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    legal_name: str | None = None
    business_type: str | None = None
    gstin: str | None = None
    timezone: str | None = None
    default_currency: str | None = Field(default=None, min_length=3, max_length=3)
    fiscal_year_start_month: int | None = Field(default=None, ge=1, le=12)
    due_soon_window_days: int | None = Field(default=None, ge=1, le=60)
    allow_invoice_number_reuse: bool | None = None
    onboarding_completed: bool | None = None


class SwitchOrgRequest(BaseModel):
    organization_id: str


class InviteMemberRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=150)
    role: Role = Role.OPERATOR
    temporary_password: str = Field(min_length=8, max_length=128)


def _set_session_cookies(response: Response, raw_token: str, raw_csrf: str) -> None:
    settings = get_settings()
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=raw_csrf,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        path="/",
    )


async def _create_session(
    db: AsyncSession, user_id: str, active_org_id: str | None
) -> tuple[str, str]:
    settings = get_settings()
    raw_token = generate_opaque_token(32)
    raw_csrf = generate_opaque_token(24)
    sess = AuthSession(
        token_hash=hash_token(raw_token),
        csrf_token_hash=hash_token(raw_csrf),
        user_id=user_id,
        active_organization_id=active_org_id,
        expires_at=datetime.now(UTC) + timedelta(hours=settings.session_ttl_hours),
    )
    db.add(sess)
    return raw_token, raw_csrf


def _serialize_org(org: Organization, role: str) -> dict:
    return {
        "id": org.id,
        "name": org.name,
        "legal_name": org.legal_name,
        "business_type": org.business_type,
        "gstin": org.gstin,
        "country": org.country,
        "timezone": org.timezone,
        "default_currency": org.default_currency,
        "fiscal_year_start_month": org.fiscal_year_start_month,
        "due_soon_window_days": org.due_soon_window_days,
        "allow_invoice_number_reuse": org.allow_invoice_number_reuse,
        "onboarding_completed": org.onboarding_completed,
        "role": role,
        "created_at": org.created_at.isoformat(),
    }


@router.post("/signup", status_code=201)
async def signup(
    payload: SignupRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict:
    email_norm = payload.email.lower().strip()
    existing = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
    if existing:
        raise conflict("EMAIL_EXISTS", "An account with this email already exists.")

    user = User(
        id=str(uuid.uuid4()),
        email=email_norm,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        status="active",
    )
    db.add(user)
    await db.flush()

    active_org: Organization | None = None
    if payload.organization_name and payload.organization_name.strip():
        active_org = Organization(
            id=str(uuid.uuid4()),
            name=payload.organization_name.strip(),
            onboarding_completed=False,
        )
        db.add(active_org)
        await db.flush()
        mem = Membership(
            organization_id=active_org.id,
            user_id=user.id,
            role=Role.OWNER.value,
            joined_at=datetime.now(UTC),
        )
        db.add(mem)
        await record_audit(
            db,
            organization_id=active_org.id,
            actor_id=user.id,
            action="workspace.created",
            resource_type="organization",
            resource_id=active_org.id,
            after={"name": active_org.name},
        )

    raw_token, raw_csrf = await _create_session(db, user.id, active_org.id if active_org else None)
    await db.commit()
    _set_session_cookies(response, raw_token, raw_csrf)
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
        },
        "active_organization": _serialize_org(active_org, Role.OWNER.value) if active_org else None,
        "csrf_token": raw_csrf,
    }


@router.post("/login")
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict:
    email_norm = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise unauthorized("Invalid email or password.")

    memberships = (
        await db.execute(select(Membership).where(Membership.user_id == user.id))
    ).scalars().all()
    active_org_id = memberships[0].organization_id if memberships else None
    raw_token, raw_csrf = await _create_session(db, user.id, active_org_id)
    await db.commit()
    _set_session_cookies(response, raw_token, raw_csrf)

    active_org_data = None
    if active_org_id:
        org = (
            await db.execute(select(Organization).where(Organization.id == active_org_id))
        ).scalar_one_or_none()
        if org:
            active_org_data = _serialize_org(org, memberships[0].role)

    return {
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
        "active_organization": active_org_data,
        "csrf_token": raw_csrf,
    }


@router.post("/logout")
async def logout(
    response: Response,
    ctx: AuthContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    ctx.session.revoked_at = datetime.now(UTC)
    await db.commit()
    settings = get_settings()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return {"status": "signed_out"}


@router.get("/me")
async def me(
    ctx: AuthContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(Organization, Membership.role)
            .join(Membership, Membership.organization_id == Organization.id)
            .where(Membership.user_id == ctx.user.id)
            .order_by(Organization.created_at.asc())
        )
    ).all()
    orgs = [_serialize_org(o, r) for o, r in rows]
    active = _serialize_org(ctx.organization, ctx.role) if ctx.organization and ctx.role else None
    return {
        "user": {
            "id": ctx.user.id,
            "email": ctx.user.email,
            "display_name": ctx.user.display_name,
        },
        "active_organization": active,
        "organizations": orgs,
    }


@router.post("/organizations", status_code=201)
async def create_organization(
    payload: OrgCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org = Organization(
        id=str(uuid.uuid4()),
        name=payload.name.strip(),
        legal_name=payload.legal_name,
        business_type=payload.business_type,
        gstin=payload.gstin.upper().strip() if payload.gstin else None,
        timezone=payload.timezone,
        default_currency=payload.default_currency.upper(),
        fiscal_year_start_month=payload.fiscal_year_start_month,
        due_soon_window_days=payload.due_soon_window_days,
        onboarding_completed=True,
    )
    db.add(org)
    await db.flush()
    db.add(
        Membership(
            organization_id=org.id,
            user_id=ctx.user.id,
            role=Role.OWNER.value,
        )
    )
    ctx.session.active_organization_id = org.id
    await record_audit(
        db,
        organization_id=org.id,
        actor_id=ctx.user.id,
        action="workspace.created",
        resource_type="organization",
        resource_id=org.id,
        after={"name": org.name, "currency": org.default_currency},
    )
    await db.commit()
    return _serialize_org(org, Role.OWNER.value)


@router.patch("/organizations/current")
async def update_current_organization(
    payload: OrgUpdateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.MANAGE_SETTINGS)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org = ctx.organization
    assert org is not None
    before = {"name": org.name, "due_soon_window_days": org.due_soon_window_days}
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "default_currency" and value:
            value = value.upper()
        if field == "gstin" and value:
            value = value.upper().strip()
        setattr(org, field, value)
    await record_audit(
        db,
        organization_id=org.id,
        actor_id=ctx.user.id,
        action="workspace.updated",
        resource_type="organization",
        resource_id=org.id,
        before=before,
        after=payload.model_dump(exclude_unset=True),
    )
    await db.commit()
    return _serialize_org(org, ctx.role or Role.OWNER.value)


@router.post("/organizations/switch")
async def switch_organization(
    payload: SwitchOrgRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    mem = (
        await db.execute(
            select(Membership).where(
                Membership.user_id == ctx.user.id,
                Membership.organization_id == payload.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not mem:
        raise forbidden("You are not a member of that organization.")
    org = (
        await db.execute(
            select(Organization).where(Organization.id == payload.organization_id)
        )
    ).scalar_one_or_none()
    if not org:
        raise bad_request("ORG_NOT_FOUND", "Organization not found.")
    ctx.session.active_organization_id = org.id
    await db.commit()
    return _serialize_org(org, mem.role)


@router.get("/members")
async def list_members(
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(
            select(User, Membership)
            .join(Membership, Membership.user_id == User.id)
            .where(Membership.organization_id == ctx.org_id)
            .order_by(Membership.joined_at.asc())
        )
    ).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "display_name": u.display_name,
            "role": m.role,
            "joined_at": m.joined_at.isoformat(),
        }
        for u, m in rows
    ]


@router.post("/members/invite", status_code=201)
async def invite_member(
    payload: InviteMemberRequest,
    request: Request,
    ctx: AuthContext = Depends(require_permission(Permission.MANAGE_USERS)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    email_norm = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
    if not user:
        user = User(
            id=str(uuid.uuid4()),
            email=email_norm,
            display_name=payload.display_name.strip(),
            password_hash=hash_password(payload.temporary_password),
            status="active",
        )
        db.add(user)
        await db.flush()

    existing_mem = (
        await db.execute(
            select(Membership).where(
                Membership.organization_id == ctx.org_id,
                Membership.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if existing_mem:
        raise conflict("ALREADY_MEMBER", "User is already a member of this workspace.")

    mem = Membership(
        organization_id=ctx.org_id,
        user_id=user.id,
        role=payload.role.value,
        invited_by=ctx.user.id,
    )
    db.add(mem)
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="teammate.invited",
        resource_type="membership",
        resource_id=user.id,
        request_id=request.headers.get("X-Request-ID"),
        after={"email": email_norm, "role": payload.role.value},
    )
    await db.commit()
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": mem.role,
        "joined_at": mem.joined_at.isoformat(),
    }
