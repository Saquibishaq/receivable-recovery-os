import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.database import get_db
from src.core.deps import AuthContext, require_permission
from src.core.errors import bad_request, forbidden, not_found
from src.core.rbac import Permission
from src.core.security import create_signed_download_token, verify_signed_download_token
from src.evidence.completeness import evaluate_evidence_checklist
from src.evidence.storage import get_storage
from src.models import (
    Approval,
    AuditLog,
    BusinessEvent,
    Buyer,
    Document,
    EvidenceChecklistOverride,
    EvidenceLink,
    EvidencePackExport,
    FollowUp,
    Invoice,
)
from src.reporting.evidence_pack import generate_evidence_pack_zip
from src.timeline.service import record_audit, record_event
from src.workflow.templates import FOLLOWUP_TEMPLATES, render_followup_draft

router = APIRouter(tags=["workflow"])


class DraftFollowUpRequest(BaseModel):
    template_id: str = "overdue_factual"
    channel: str = "email"
    recipient: str | None = None
    subject: str | None = None
    body: str | None = None


class ApproveFollowUpRequest(BaseModel):
    decision: str = Field(default="approved")  # approved | rejected
    note: str | None = None
    subject: str | None = None
    body: str | None = None


class RecordOutcomeRequest(BaseModel):
    outcome_note: str = Field(min_length=1, max_length=1000)
    promised_date: date | None = None
    mark_manually_sent: bool = True


class GeneratePackRequest(BaseModel):
    invoice_id: str


@router.get("/follow-ups/templates")
async def list_templates(
    _: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
) -> list[dict]:
    return list(FOLLOWUP_TEMPLATES.values())


@router.get("/follow-ups")
async def list_follow_ups(
    state: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(FollowUp, Invoice.invoice_number, Buyer.legal_name)
        .join(Invoice, Invoice.id == FollowUp.invoice_id)
        .join(Buyer, Buyer.id == Invoice.buyer_id)
        .where(FollowUp.organization_id == ctx.org_id)
    )
    if state and state != "all":
        stmt = stmt.where(FollowUp.approval_state == state)
    rows = (await db.execute(stmt.order_by(FollowUp.created_at.desc()))).all()
    return [
        {
            "id": f.id,
            "invoice_id": f.invoice_id,
            "invoice_number": inv_no,
            "buyer_name": buyer_name,
            "channel": f.channel,
            "recipient": f.recipient,
            "subject": f.subject,
            "body": f.body,
            "template_id": f.template_id,
            "ai_assisted": f.ai_assisted,
            "approval_state": f.approval_state,
            "delivery_status": f.delivery_status,
            "outcome_note": f.outcome_note,
            "promised_date": f.promised_date.isoformat() if f.promised_date else None,
            "approved_by": f.approved_by,
            "approved_at": f.approved_at.isoformat() if f.approved_at else None,
            "sent_at": f.sent_at.isoformat() if f.sent_at else None,
            "created_at": f.created_at.isoformat(),
        }
        for f, inv_no, buyer_name in rows
    ]


@router.post("/invoices/{invoice_id}/follow-ups/draft", status_code=201)
async def create_followup_draft(
    invoice_id: str,
    payload: DraftFollowUpRequest,
    ctx: AuthContext = Depends(require_permission(Permission.DRAFT_FOLLOWUP)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = (
        await db.execute(
            select(Invoice, Buyer)
            .join(Buyer, Buyer.id == Invoice.buyer_id)
            .where(Invoice.id == invoice_id, Invoice.organization_id == ctx.org_id)
        )
    ).one_or_none()
    if not row:
        raise not_found("invoice")
    inv, buyer = row
    org = ctx.organization
    assert org is not None

    subj, body = render_followup_draft(
        template_id=payload.template_id,
        org_name=org.name,
        buyer_name=buyer.legal_name,
        buyer_contact=buyer.contact_name,
        invoice_number=inv.invoice_number,
        issue_date=inv.issue_date.isoformat(),
        due_date=inv.due_date.isoformat(),
        outstanding_minor=inv.outstanding_minor,
        currency=inv.currency,
    )
    recipient = payload.recipient or buyer.contact_email or "accounts@buyer-not-set.local"
    fu = FollowUp(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        invoice_id=inv.id,
        channel=payload.channel,
        recipient=recipient,
        subject=payload.subject or subj,
        body=payload.body or body,
        template_id=payload.template_id,
        ai_assisted=True,
        approval_state="pending_approval",
        delivery_status="not_sent",
        created_by=ctx.user.id,
    )
    db.add(fu)
    await record_event(
        db,
        organization_id=ctx.org_id,
        entity_type="invoice",
        entity_id=inv.id,
        event_type="followup.draft_created",
        actor_id=ctx.user.id,
        payload={"followup_id": fu.id, "template_id": payload.template_id},
    )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="followup.draft_created",
        resource_type="follow_up",
        resource_id=fu.id,
        after={"invoice_id": inv.id, "recipient": recipient},
    )
    await db.commit()
    return {
        "id": fu.id,
        "invoice_id": fu.invoice_id,
        "recipient": fu.recipient,
        "subject": fu.subject,
        "body": fu.body,
        "approval_state": fu.approval_state,
        "delivery_status": fu.delivery_status,
        "ai_assisted": fu.ai_assisted,
    }


@router.post("/follow-ups/{followup_id}/approve")
async def approve_followup(
    followup_id: str,
    payload: ApproveFollowUpRequest,
    ctx: AuthContext = Depends(require_permission(Permission.APPROVE_FOLLOWUP)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    fu = (
        await db.execute(
            select(FollowUp).where(FollowUp.id == followup_id, FollowUp.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not fu:
        raise not_found("follow_up")
    if payload.decision not in {"approved", "rejected"}:
        raise bad_request("INVALID_DECISION", "Decision must be 'approved' or 'rejected'.")

    if payload.subject is not None:
        fu.subject = payload.subject
    if payload.body is not None:
        fu.body = payload.body
    fu.approval_state = payload.decision
    fu.approved_by = ctx.user.id
    fu.approved_at = datetime.now(UTC)

    db.add(
        Approval(
            id=str(uuid.uuid4()),
            organization_id=ctx.org_id,
            action_type="follow_up.send",
            target_id=fu.id,
            requested_by=fu.created_by,
            approved_by=ctx.user.id,
            decision=payload.decision,
            note=payload.note,
        )
    )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action=f"followup.{payload.decision}",
        resource_type="follow_up",
        resource_id=fu.id,
        after={"decision": payload.decision, "subject": fu.subject},
    )
    await db.commit()
    return {
        "id": fu.id,
        "approval_state": fu.approval_state,
        "approved_at": fu.approved_at.isoformat(),
    }


@router.post("/follow-ups/{followup_id}/record-outcome")
async def record_followup_outcome(
    followup_id: str,
    payload: RecordOutcomeRequest,
    ctx: AuthContext = Depends(require_permission(Permission.SEND_FOLLOWUP)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    fu = (
        await db.execute(
            select(FollowUp).where(FollowUp.id == followup_id, FollowUp.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not fu:
        raise not_found("follow_up")
    if fu.approval_state != "approved":
        raise bad_request(
            "APPROVAL_REQUIRED",
            "Follow-up must be explicitly approved before recording it as sent.",
        )

    fu.outcome_note = payload.outcome_note
    fu.promised_date = payload.promised_date
    if payload.mark_manually_sent:
        fu.delivery_status = "manual_sent"
        fu.sent_at = datetime.now(UTC)

    await record_event(
        db,
        organization_id=ctx.org_id,
        entity_type="invoice",
        entity_id=fu.invoice_id,
        event_type="followup.manual_outcome_recorded",
        actor_id=ctx.user.id,
        payload={
            "followup_id": fu.id,
            "delivery_status": fu.delivery_status,
            "promised_date": payload.promised_date.isoformat() if payload.promised_date else None,
        },
    )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="followup.outcome_recorded",
        resource_type="follow_up",
        resource_id=fu.id,
        after={"delivery_status": fu.delivery_status},
    )
    await db.commit()
    return {
        "id": fu.id,
        "delivery_status": fu.delivery_status,
        "sent_at": fu.sent_at.isoformat() if fu.sent_at else None,
    }


@router.post("/follow-ups/{followup_id}/send")
async def send_followup(
    followup_id: str,
    ctx: AuthContext = Depends(require_permission(Permission.SEND_FOLLOWUP)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Real outbound email sending is gated behind ENABLE_EMAIL_SEND + explicit approval."""
    fu = (
        await db.execute(
            select(FollowUp).where(FollowUp.id == followup_id, FollowUp.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not fu:
        raise not_found("follow_up")
    if fu.approval_state != "approved":
        raise bad_request("APPROVAL_REQUIRED", "Follow-up requires explicit approval before sending.")

    if not get_settings().enable_email_send:
        return {
            "id": fu.id,
            "delivery_status": "manual_fallback",
            "message": (
                "Outbound email adapter is disabled in this environment. "
                "Copy/export the approved draft and record manual send outcome."
            ),
        }
    return {
        "id": fu.id,
        "delivery_status": "not_configured",
        "message": "No external email provider configured yet.",
    }


# ---------------------------------------------------------------------------
# Evidence Pack Exports & Audit Log
# ---------------------------------------------------------------------------


@router.post("/evidence-packs", status_code=201)
async def create_evidence_pack(
    payload: GeneratePackRequest,
    ctx: AuthContext = Depends(require_permission(Permission.EXPORT_PACK)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = (
        await db.execute(
            select(Invoice, Buyer)
            .join(Buyer, Buyer.id == Invoice.buyer_id)
            .where(Invoice.id == payload.invoice_id, Invoice.organization_id == ctx.org_id)
        )
    ).one_or_none()
    if not row:
        raise not_found("invoice")
    inv, buyer = row
    org = ctx.organization
    assert org is not None

    prev_count = (
        await db.execute(
            select(func.count(EvidencePackExport.id)).where(
                EvidencePackExport.organization_id == ctx.org_id,
                EvidencePackExport.invoice_id == inv.id,
            )
        )
    ).scalar_one()
    version = int(prev_count) + 1

    links = (
        await db.execute(
            select(EvidenceLink, Document)
            .join(Document, Document.id == EvidenceLink.document_id)
            .where(
                EvidenceLink.organization_id == ctx.org_id,
                EvidenceLink.entity_type == "invoice",
                EvidenceLink.entity_id == inv.id,
            )
        )
    ).all()
    overrides = (
        await db.execute(
            select(EvidenceChecklistOverride).where(
                EvidenceChecklistOverride.organization_id == ctx.org_id,
                EvidenceChecklistOverride.invoice_id == inv.id,
            )
        )
    ).scalars().all()
    follow_ups = (
        await db.execute(
            select(FollowUp)
            .where(FollowUp.organization_id == ctx.org_id, FollowUp.invoice_id == inv.id)
            .order_by(FollowUp.created_at.asc())
        )
    ).scalars().all()
    events = (
        await db.execute(
            select(BusinessEvent)
            .where(
                BusinessEvent.organization_id == ctx.org_id,
                BusinessEvent.entity_type == "invoice",
                BusinessEvent.entity_id == inv.id,
            )
            .order_by(BusinessEvent.occurred_at.asc())
        )
    ).scalars().all()

    chk = evaluate_evidence_checklist(
        invoice=inv,
        links=[ln for ln, _ in links],
        overrides=list(overrides),
        followup_count=len(follow_ups),
    )

    storage = get_storage()
    file_blobs: dict[str, bytes] = {}
    doc_dicts: list[dict] = []
    for ln, doc in links:
        try:
            file_blobs[doc.id] = storage.get_bytes(key=doc.storage_key)
        except FileNotFoundError:
            pass
        doc_dicts.append(
            {
                "id": doc.id,
                "original_name": doc.original_name,
                "document_type": doc.document_type,
                "evidence_type": ln.evidence_type,
                "sha256": doc.sha256,
            }
        )

    zip_bytes, zip_hash, manifest = generate_evidence_pack_zip(
        organization_name=org.name,
        invoice={
            "invoice_number": inv.invoice_number,
            "po_number": inv.po_number,
            "issue_date": inv.issue_date.isoformat(),
            "due_date": inv.due_date.isoformat(),
            "due_date_provenance": inv.due_date_provenance,
            "delivery_date": inv.delivery_date.isoformat() if inv.delivery_date else None,
            "acceptance_date": inv.acceptance_date.isoformat() if inv.acceptance_date else None,
            "total_minor": inv.total_minor,
            "outstanding_minor": inv.outstanding_minor,
            "currency": inv.currency,
            "status": inv.status,
            "source_system": inv.source_system,
        },
        buyer={"legal_name": buyer.legal_name, "gstin": buyer.gstin},
        checklist=chk,
        timeline=[
            {"occurred_at": e.occurred_at.isoformat(), "event_type": e.event_type} for e in events
        ],
        follow_ups=[
            {
                "channel": f.channel,
                "recipient": f.recipient,
                "subject": f.subject,
                "approval_state": f.approval_state,
                "delivery_status": f.delivery_status,
            }
            for f in follow_ups
        ],
        documents=doc_dicts,
        file_blobs=file_blobs,
        version=version,
    )

    export_id = str(uuid.uuid4())
    safe_inv = inv.invoice_number.replace("/", "_")
    file_name = f"evidence_pack_{safe_inv}_v{version}.zip"
    storage_key = f"{ctx.org_id}/exports/{export_id}_{file_name}"
    storage.put_bytes(key=storage_key, data=zip_bytes)

    exp_row = EvidencePackExport(
        id=export_id,
        organization_id=ctx.org_id,
        invoice_id=inv.id,
        version=version,
        storage_key=storage_key,
        file_name=file_name,
        sha256=zip_hash,
        size_bytes=len(zip_bytes),
        manifest_json=manifest,
        requested_by=ctx.user.id,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    db.add(exp_row)
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="evidence_pack.generated",
        resource_type="evidence_pack",
        resource_id=exp_row.id,
        after={"invoice_id": inv.id, "version": version, "sha256": zip_hash},
    )
    await db.commit()

    token, exp_ts = create_signed_download_token(
        resource_type="export",
        resource_id=exp_row.id,
        organization_id=ctx.org_id,
    )
    return {
        "id": exp_row.id,
        "version": version,
        "file_name": file_name,
        "sha256": zip_hash,
        "size_bytes": len(zip_bytes),
        "download_url": f"/api/v1/exports/{exp_row.id}?token={token}",
        "url_expires_at": exp_ts,
        "manifest": manifest,
    }


@router.get("/evidence-packs")
async def list_evidence_packs(
    invoice_id: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = select(EvidencePackExport).where(EvidencePackExport.organization_id == ctx.org_id)
    if invoice_id:
        stmt = stmt.where(EvidencePackExport.invoice_id == invoice_id)
    packs = (await db.execute(stmt.order_by(EvidencePackExport.created_at.desc()))).scalars().all()
    out = []
    for p in packs:
        token, exp_ts = create_signed_download_token(
            resource_type="export",
            resource_id=p.id,
            organization_id=ctx.org_id,
        )
        out.append(
            {
                "id": p.id,
                "invoice_id": p.invoice_id,
                "version": p.version,
                "file_name": p.file_name,
                "sha256": p.sha256,
                "size_bytes": p.size_bytes,
                "download_url": f"/api/v1/exports/{p.id}?token={token}",
                "url_expires_at": exp_ts,
                "created_at": p.created_at.isoformat(),
            }
        )
    return out


@router.get("/exports/{export_id}")
async def download_export(
    export_id: str,
    token: str = Query(...),
    ctx: AuthContext = Depends(require_permission(Permission.EXPORT_PACK)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if not verify_signed_download_token(
        token=token,
        resource_type="export",
        resource_id=export_id,
        organization_id=ctx.org_id,
    ):
        raise forbidden("Export download link is invalid or expired.")
    exp_row = (
        await db.execute(
            select(EvidencePackExport).where(
                EvidencePackExport.id == export_id,
                EvidencePackExport.organization_id == ctx.org_id,
            )
        )
    ).scalar_one_or_none()
    if not exp_row:
        raise not_found("evidence_pack")
    data = get_storage().get_bytes(key=exp_row.storage_key)
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="evidence_pack.downloaded",
        resource_type="evidence_pack",
        resource_id=exp_row.id,
    )
    await db.commit()
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{exp_row.file_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/audit-log")
async def get_audit_log(
    limit: int = Query(default=100, le=500),
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_AUDIT_LOG)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    logs = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.organization_id == ctx.org_id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": a.id,
            "actor_id": a.actor_id,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "before_hash": a.before_hash,
            "after_hash": a.after_hash,
            "metadata": a.metadata_json,
            "created_at": a.created_at.isoformat(),
        }
        for a in logs
    ]
