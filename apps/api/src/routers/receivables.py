import csv
import io
import uuid
from datetime import UTC, date, datetime
from typing import Any

import openpyxl
from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.deps import AuthContext, require_permission
from src.core.errors import bad_request, conflict, not_found
from src.core.money import decimal_to_minor
from src.core.rbac import Permission
from src.evidence.completeness import derive_invoice_status, evaluate_evidence_checklist
from src.models import (
    BusinessEvent,
    Buyer,
    Document,
    EvidenceChecklistOverride,
    EvidenceLink,
    FollowUp,
    Invoice,
    Payment,
    PaymentAllocation,
)
from src.timeline.service import record_audit, record_event

router = APIRouter(tags=["receivables"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class BuyerCreateRequest(BaseModel):
    legal_name: str = Field(min_length=1, max_length=250)
    trade_name: str | None = None
    gstin: str | None = Field(default=None, max_length=20)
    contact_name: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    address: str | None = None
    notes: str | None = None


class InvoiceCreateRequest(BaseModel):
    buyer_id: str
    invoice_number: str = Field(min_length=1, max_length=120)
    po_number: str | None = None
    issue_date: date
    due_date: date
    due_date_provenance: str = "manually_entered"
    delivery_date: date | None = None
    acceptance_date: date | None = None
    objection_date: date | None = None
    currency: str = Field(default="INR", min_length=3, max_length=3)
    subtotal_amount: str | None = None
    tax_amount: str | None = None
    total_amount: str
    source_status: str | None = None
    notes: str | None = None


class InvoiceUpdateRequest(BaseModel):
    po_number: str | None = None
    due_date: date | None = None
    due_date_provenance: str | None = None
    delivery_date: date | None = None
    acceptance_date: date | None = None
    objection_date: date | None = None
    status: str | None = None
    dispute_reason: str | None = None
    notes: str | None = None


class PaymentCreateRequest(BaseModel):
    payment_date: date
    amount: str
    currency: str = Field(default="INR", min_length=3, max_length=3)
    source_ref: str | None = None
    notes: str | None = None


def _serialize_buyer(b: Buyer) -> dict[str, Any]:
    return {
        "id": b.id,
        "legal_name": b.legal_name,
        "trade_name": b.trade_name,
        "gstin": b.gstin,
        "contact_name": b.contact_name,
        "contact_email": b.contact_email,
        "contact_phone": b.contact_phone,
        "address": b.address,
        "notes": b.notes,
        "created_at": b.created_at.isoformat(),
    }


def _serialize_invoice(
    inv: Invoice,
    buyer_name: str = "",
    completeness_pct: int | None = None,
    last_followup_at: str | None = None,
) -> dict[str, Any]:
    return {
        "id": inv.id,
        "buyer_id": inv.buyer_id,
        "buyer_name": buyer_name,
        "invoice_number": inv.invoice_number,
        "po_number": inv.po_number,
        "external_ref": inv.external_ref,
        "issue_date": inv.issue_date.isoformat(),
        "due_date": inv.due_date.isoformat(),
        "due_date_provenance": inv.due_date_provenance,
        "delivery_date": inv.delivery_date.isoformat() if inv.delivery_date else None,
        "acceptance_date": inv.acceptance_date.isoformat() if inv.acceptance_date else None,
        "objection_date": inv.objection_date.isoformat() if inv.objection_date else None,
        "currency": inv.currency,
        "subtotal_minor": inv.subtotal_minor,
        "tax_minor": inv.tax_minor,
        "total_minor": inv.total_minor,
        "outstanding_minor": inv.outstanding_minor,
        "status": inv.status,
        "source_status": inv.source_status,
        "source_system": inv.source_system,
        "dispute_reason": inv.dispute_reason,
        "notes": inv.notes,
        "is_demo": inv.is_demo,
        "evidence_completeness": completeness_pct,
        "last_followup_at": last_followup_at,
        "created_at": inv.created_at.isoformat(),
        "updated_at": inv.updated_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# Buyers
# ---------------------------------------------------------------------------


@router.get("/buyers")
async def list_buyers(
    search: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = select(Buyer).where(Buyer.organization_id == ctx.org_id)
    if search:
        pat = f"%{search.strip()}%"
        stmt = stmt.where(or_(Buyer.legal_name.ilike(pat), Buyer.gstin.ilike(pat)))
    buyers = (await db.execute(stmt.order_by(Buyer.legal_name.asc()))).scalars().all()
    results = []
    for b in buyers:
        inv_stats = (
            await db.execute(
                select(
                    func.count(Invoice.id),
                    func.coalesce(func.sum(Invoice.outstanding_minor), 0),
                ).where(
                    Invoice.organization_id == ctx.org_id,
                    Invoice.buyer_id == b.id,
                    Invoice.status != "archived",
                )
            )
        ).one()
        data = _serialize_buyer(b)
        data["invoice_count"] = int(inv_stats[0])
        data["outstanding_minor"] = int(inv_stats[1])
        results.append(data)
    return results


@router.post("/buyers", status_code=201)
async def create_buyer(
    payload: BuyerCreateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.EDIT_INVOICE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    buyer = Buyer(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        legal_name=payload.legal_name.strip(),
        trade_name=payload.trade_name,
        gstin=payload.gstin.upper().strip() if payload.gstin else None,
        contact_name=payload.contact_name,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        address=payload.address,
        notes=payload.notes,
    )
    db.add(buyer)
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="buyer.created",
        resource_type="buyer",
        resource_id=buyer.id,
        after={"legal_name": buyer.legal_name},
    )
    await db.commit()
    return _serialize_buyer(buyer)


@router.get("/buyers/{buyer_id}")
async def get_buyer_profile(
    buyer_id: str,
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    buyer = (
        await db.execute(
            select(Buyer).where(Buyer.id == buyer_id, Buyer.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not buyer:
        raise not_found("buyer")

    invoices = (
        await db.execute(
            select(Invoice)
            .where(Invoice.organization_id == ctx.org_id, Invoice.buyer_id == buyer.id)
            .order_by(Invoice.due_date.asc())
        )
    ).scalars().all()
    today = date.today()
    total_open = sum(i.outstanding_minor for i in invoices if i.outstanding_minor > 0)
    total_overdue = sum(
        i.outstanding_minor for i in invoices if i.outstanding_minor > 0 and i.due_date < today
    )
    return {
        "buyer": _serialize_buyer(buyer),
        "summary": {
            "invoice_count": len(invoices),
            "outstanding_minor": total_open,
            "overdue_minor": total_overdue,
            "paid_count": sum(1 for i in invoices if i.status == "paid"),
        },
        "invoices": [_serialize_invoice(i, buyer.legal_name) for i in invoices],
    }


# ---------------------------------------------------------------------------
# Invoices & Dashboard Overview
# ---------------------------------------------------------------------------


@router.get("/receivables/overview")
async def get_overview(
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org = ctx.organization
    assert org is not None
    invoices = (
        await db.execute(
            select(Invoice, Buyer.legal_name)
            .join(Buyer, Buyer.id == Invoice.buyer_id)
            .where(Invoice.organization_id == ctx.org_id, Invoice.status != "archived")
            .order_by(Invoice.due_date.asc())
        )
    ).all()

    today = date.today()
    total_open = 0
    overdue_minor = 0
    due_soon_minor = 0
    disputed_minor = 0
    overdue_count = 0
    due_soon_count = 0
    evidence_gap_count = 0
    ageing = {"current": 0, "d1_30": 0, "d31_60": 0, "d61_90": 0, "d90_plus": 0}
    next_actions: list[dict[str, Any]] = []

    for inv, buyer_name in invoices:
        derived = derive_invoice_status(
            current_status=inv.status,
            outstanding_minor=inv.outstanding_minor,
            total_minor=inv.total_minor,
            due_date=inv.due_date,
            due_soon_window_days=org.due_soon_window_days,
            today=today,
        )
        if inv.outstanding_minor > 0:
            total_open += inv.outstanding_minor
            days_past = (today - inv.due_date).days
            if days_past <= 0:
                ageing["current"] += inv.outstanding_minor
            elif days_past <= 30:
                ageing["d1_30"] += inv.outstanding_minor
            elif days_past <= 60:
                ageing["d31_60"] += inv.outstanding_minor
            elif days_past <= 90:
                ageing["d61_90"] += inv.outstanding_minor
            else:
                ageing["d90_plus"] += inv.outstanding_minor

            if derived == "overdue":
                overdue_minor += inv.outstanding_minor
                overdue_count += 1
            elif derived == "due_soon":
                due_soon_minor += inv.outstanding_minor
                due_soon_count += 1
            elif derived == "disputed":
                disputed_minor += inv.outstanding_minor

        links = (
            await db.execute(
                select(EvidenceLink).where(
                    EvidenceLink.organization_id == ctx.org_id,
                    EvidenceLink.entity_type == "invoice",
                    EvidenceLink.entity_id == inv.id,
                )
            )
        ).scalars().all()
        overrides = (
            await db.execute(
                select(EvidenceChecklistOverride).where(
                    EvidenceChecklistOverride.organization_id == ctx.org_id,
                    EvidenceChecklistOverride.invoice_id == inv.id,
                )
            )
        ).scalars().all()
        chk = evaluate_evidence_checklist(invoice=inv, links=list(links), overrides=list(overrides))
        if inv.outstanding_minor > 0 and chk["completeness_percent"] < 80:
            evidence_gap_count += 1
        if inv.outstanding_minor > 0 and (derived in {"overdue", "due_soon", "disputed"} or chk["flags"]):
            next_actions.append(
                {
                    "invoice_id": inv.id,
                    "invoice_number": inv.invoice_number,
                    "buyer_name": buyer_name,
                    "due_date": inv.due_date.isoformat(),
                    "outstanding_minor": inv.outstanding_minor,
                    "currency": inv.currency,
                    "status": derived,
                    "completeness_percent": chk["completeness_percent"],
                    "primary_reason": (
                        chk["flags"][0]["label"] if chk["flags"] else f"Status: {derived}"
                    ),
                }
            )

    pending_docs = (
        await db.execute(
            select(func.count(Document.id)).where(
                Document.organization_id == ctx.org_id,
                Document.extraction_status == "needs_review",
            )
        )
    ).scalar_one()

    pending_approvals = (
        await db.execute(
            select(func.count(FollowUp.id)).where(
                FollowUp.organization_id == ctx.org_id,
                FollowUp.approval_state == "pending_approval",
            )
        )
    ).scalar_one()

    return {
        "as_of_date": today.isoformat(),
        "freshness_utc": datetime.now(UTC).isoformat(),
        "currency": org.default_currency,
        "due_soon_window_days": org.due_soon_window_days,
        "metrics": {
            "total_open_minor": total_open,
            "overdue_minor": overdue_minor,
            "overdue_count": overdue_count,
            "due_soon_minor": due_soon_minor,
            "due_soon_count": due_soon_count,
            "disputed_minor": disputed_minor,
            "evidence_gap_count": evidence_gap_count,
            "pending_extractions": int(pending_docs),
            "pending_approvals": int(pending_approvals),
            "total_invoices": len(invoices),
        },
        "ageing": ageing,
        "next_actions": next_actions[:10],
    }


@router.get("/receivables")
async def list_receivables(
    status: str | None = Query(default=None),
    buyer_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    due_before: date | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org = ctx.organization
    assert org is not None
    stmt = (
        select(Invoice, Buyer.legal_name)
        .join(Buyer, Buyer.id == Invoice.buyer_id)
        .where(Invoice.organization_id == ctx.org_id)
    )
    if buyer_id:
        stmt = stmt.where(Invoice.buyer_id == buyer_id)
    if due_before:
        stmt = stmt.where(Invoice.due_date <= due_before)
    if search:
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Invoice.invoice_number.ilike(pat),
                Invoice.po_number.ilike(pat),
                Buyer.legal_name.ilike(pat),
            )
        )
    rows = (await db.execute(stmt.order_by(Invoice.due_date.asc()))).all()
    items = []
    for inv, buyer_name in rows:
        derived = derive_invoice_status(
            current_status=inv.status,
            outstanding_minor=inv.outstanding_minor,
            total_minor=inv.total_minor,
            due_date=inv.due_date,
            due_soon_window_days=org.due_soon_window_days,
        )
        inv.status = derived
        if status and status != "all" and derived != status:
            continue
        links = (
            await db.execute(
                select(EvidenceLink).where(
                    EvidenceLink.organization_id == ctx.org_id,
                    EvidenceLink.entity_type == "invoice",
                    EvidenceLink.entity_id == inv.id,
                )
            )
        ).scalars().all()
        overrides = (
            await db.execute(
                select(EvidenceChecklistOverride).where(
                    EvidenceChecklistOverride.organization_id == ctx.org_id,
                    EvidenceChecklistOverride.invoice_id == inv.id,
                )
            )
        ).scalars().all()
        chk = evaluate_evidence_checklist(invoice=inv, links=list(links), overrides=list(overrides))
        last_fu = (
            await db.execute(
                select(FollowUp.created_at)
                .where(FollowUp.organization_id == ctx.org_id, FollowUp.invoice_id == inv.id)
                .order_by(FollowUp.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        items.append(
            _serialize_invoice(
                inv,
                buyer_name,
                chk["completeness_percent"],
                last_fu.isoformat() if last_fu else None,
            )
        )
    return {"items": items, "total": len(items)}


@router.post("/invoices", status_code=201)
async def create_invoice(
    payload: InvoiceCreateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.EDIT_INVOICE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org = ctx.organization
    assert org is not None
    buyer = (
        await db.execute(
            select(Buyer).where(Buyer.id == payload.buyer_id, Buyer.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not buyer:
        raise not_found("buyer")

    if not org.allow_invoice_number_reuse:
        dup = (
            await db.execute(
                select(Invoice).where(
                    Invoice.organization_id == ctx.org_id,
                    Invoice.buyer_id == buyer.id,
                    Invoice.invoice_number == payload.invoice_number.strip(),
                )
            )
        ).scalar_one_or_none()
        if dup:
            raise conflict(
                "DUPLICATE_INVOICE_NUMBER",
                f"Invoice '{payload.invoice_number}' already exists for this buyer.",
            )

    try:
        curr = payload.currency.upper()
        total_minor = decimal_to_minor(payload.total_amount, curr)
        tax_minor = decimal_to_minor(payload.tax_amount, curr) if payload.tax_amount else 0
        subtotal_minor = (
            decimal_to_minor(payload.subtotal_amount, curr)
            if payload.subtotal_amount
            else total_minor - tax_minor
        )
    except ValueError as exc:
        raise bad_request("INVALID_AMOUNT", str(exc)) from exc

    if total_minor <= 0:
        raise bad_request("INVALID_AMOUNT", "Invoice total must be greater than zero.")

    derived_status = derive_invoice_status(
        current_status="open",
        outstanding_minor=total_minor,
        total_minor=total_minor,
        due_date=payload.due_date,
        due_soon_window_days=org.due_soon_window_days,
    )
    inv = Invoice(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        buyer_id=buyer.id,
        owner_user_id=ctx.user.id,
        invoice_number=payload.invoice_number.strip(),
        po_number=payload.po_number.strip() if payload.po_number else None,
        issue_date=payload.issue_date,
        due_date=payload.due_date,
        due_date_provenance=payload.due_date_provenance,
        delivery_date=payload.delivery_date,
        acceptance_date=payload.acceptance_date,
        objection_date=payload.objection_date,
        currency=curr,
        subtotal_minor=subtotal_minor,
        tax_minor=tax_minor,
        total_minor=total_minor,
        outstanding_minor=total_minor,
        status=derived_status,
        source_status=payload.source_status,
        source_system="manual",
        notes=payload.notes,
    )
    db.add(inv)
    await record_event(
        db,
        organization_id=ctx.org_id,
        entity_type="invoice",
        entity_id=inv.id,
        event_type="invoice.created",
        actor_id=ctx.user.id,
        payload={"invoice_number": inv.invoice_number, "total_minor": inv.total_minor},
    )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="invoice.created",
        resource_type="invoice",
        resource_id=inv.id,
        after={"invoice_number": inv.invoice_number, "total_minor": inv.total_minor},
    )
    await db.commit()
    return _serialize_invoice(inv, buyer.legal_name)


@router.get("/invoices/{invoice_id}")
async def get_invoice_detail(
    invoice_id: str,
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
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
    inv.status = derive_invoice_status(
        current_status=inv.status,
        outstanding_minor=inv.outstanding_minor,
        total_minor=inv.total_minor,
        due_date=inv.due_date,
        due_soon_window_days=org.due_soon_window_days,
    )

    links = (
        await db.execute(
            select(EvidenceLink, Document)
            .join(Document, Document.id == EvidenceLink.document_id)
            .where(
                EvidenceLink.organization_id == ctx.org_id,
                EvidenceLink.entity_type == "invoice",
                EvidenceLink.entity_id == inv.id,
            )
            .order_by(EvidenceLink.created_at.desc())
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
            .order_by(FollowUp.created_at.desc())
        )
    ).scalars().all()
    allocations = (
        await db.execute(
            select(PaymentAllocation, Payment)
            .join(Payment, Payment.id == PaymentAllocation.payment_id)
            .where(
                PaymentAllocation.organization_id == ctx.org_id,
                PaymentAllocation.invoice_id == inv.id,
            )
            .order_by(Payment.payment_date.desc())
        )
    ).all()
    events = (
        await db.execute(
            select(BusinessEvent)
            .where(
                BusinessEvent.organization_id == ctx.org_id,
                BusinessEvent.entity_type == "invoice",
                BusinessEvent.entity_id == inv.id,
            )
            .order_by(BusinessEvent.occurred_at.desc())
        )
    ).scalars().all()

    chk = evaluate_evidence_checklist(
        invoice=inv,
        links=[ln for ln, _ in links],
        overrides=list(overrides),
        followup_count=len(follow_ups),
        payment_count=len(allocations),
    )

    return {
        "invoice": _serialize_invoice(inv, buyer.legal_name, chk["completeness_percent"]),
        "buyer": _serialize_buyer(buyer),
        "checklist": chk,
        "evidence_links": [
            {
                "id": ln.id,
                "document_id": doc.id,
                "original_name": doc.original_name,
                "document_type": doc.document_type,
                "evidence_type": ln.evidence_type,
                "review_state": ln.review_state,
                "match_rationale": ln.match_rationale,
                "sha256": doc.sha256,
                "malware_scan_state": doc.malware_scan_state,
                "created_at": ln.created_at.isoformat(),
            }
            for ln, doc in links
        ],
        "payments": [
            {
                "allocation_id": alloc.id,
                "payment_id": pay.id,
                "payment_date": pay.payment_date.isoformat(),
                "amount_minor": alloc.amount_minor,
                "currency": pay.currency,
                "source_ref": pay.source_ref,
                "verification_state": pay.verification_state,
            }
            for alloc, pay in allocations
        ],
        "follow_ups": [
            {
                "id": f.id,
                "channel": f.channel,
                "recipient": f.recipient,
                "subject": f.subject,
                "body": f.body,
                "ai_assisted": f.ai_assisted,
                "approval_state": f.approval_state,
                "delivery_status": f.delivery_status,
                "outcome_note": f.outcome_note,
                "promised_date": f.promised_date.isoformat() if f.promised_date else None,
                "created_at": f.created_at.isoformat(),
            }
            for f in follow_ups
        ],
        "timeline": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "occurred_at": e.occurred_at.isoformat(),
                "actor_id": e.actor_id,
                "payload": e.payload,
            }
            for e in events
        ],
    }


@router.patch("/invoices/{invoice_id}")
async def update_invoice(
    invoice_id: str,
    payload: InvoiceUpdateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.EDIT_INVOICE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    inv = (
        await db.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not inv:
        raise not_found("invoice")

    changes = payload.model_dump(exclude_unset=True)
    before = {
        "due_date": inv.due_date.isoformat(),
        "status": inv.status,
        "po_number": inv.po_number,
    }
    for k, v in changes.items():
        setattr(inv, k, v)

    await record_event(
        db,
        organization_id=ctx.org_id,
        entity_type="invoice",
        entity_id=inv.id,
        event_type="invoice.updated",
        actor_id=ctx.user.id,
        payload={k: str(v) for k, v in changes.items()},
    )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="invoice.updated",
        resource_type="invoice",
        resource_id=inv.id,
        before=before,
        after={k: str(v) for k, v in changes.items()},
    )
    await db.commit()
    buyer = (
        await db.execute(select(Buyer).where(Buyer.id == inv.buyer_id))
    ).scalar_one()
    return _serialize_invoice(inv, buyer.legal_name)


@router.post("/invoices/{invoice_id}/payments", status_code=201)
async def record_payment(
    invoice_id: str,
    payload: PaymentCreateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.EDIT_INVOICE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    inv = (
        await db.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not inv:
        raise not_found("invoice")

    curr = payload.currency.upper()
    if curr != inv.currency:
        raise bad_request(
            "CURRENCY_MISMATCH",
            f"Payment currency ({curr}) must match invoice currency ({inv.currency}).",
        )
    try:
        amount_minor = decimal_to_minor(payload.amount, curr)
    except ValueError as exc:
        raise bad_request("INVALID_AMOUNT", str(exc)) from exc
    if amount_minor <= 0:
        raise bad_request("INVALID_AMOUNT", "Payment amount must be greater than zero.")
    if amount_minor > inv.outstanding_minor:
        raise bad_request(
            "OVERPAYMENT_NOT_SUPPORTED",
            "Allocation exceeds invoice outstanding balance.",
        )

    payment = Payment(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        buyer_id=inv.buyer_id,
        payment_date=payload.payment_date,
        amount_minor=amount_minor,
        currency=curr,
        source_ref=payload.source_ref,
        notes=payload.notes,
        verification_state="user_verified",
        created_by=ctx.user.id,
    )
    db.add(payment)
    await db.flush()

    alloc = PaymentAllocation(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        payment_id=payment.id,
        invoice_id=inv.id,
        amount_minor=amount_minor,
        allocated_by=ctx.user.id,
    )
    db.add(alloc)

    inv.outstanding_minor -= amount_minor
    org = ctx.organization
    assert org is not None
    inv.status = derive_invoice_status(
        current_status="open" if inv.outstanding_minor > 0 else "paid",
        outstanding_minor=inv.outstanding_minor,
        total_minor=inv.total_minor,
        due_date=inv.due_date,
        due_soon_window_days=org.due_soon_window_days,
    )
    await record_event(
        db,
        organization_id=ctx.org_id,
        entity_type="invoice",
        entity_id=inv.id,
        event_type="payment.allocated",
        actor_id=ctx.user.id,
        payload={
            "amount_minor": amount_minor,
            "outstanding_minor": inv.outstanding_minor,
            "source_ref": payload.source_ref,
        },
    )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="payment.allocated",
        resource_type="invoice",
        resource_id=inv.id,
        after={"amount_minor": amount_minor, "outstanding_minor": inv.outstanding_minor},
    )
    await db.commit()
    return {
        "payment_id": payment.id,
        "allocation_id": alloc.id,
        "outstanding_minor": inv.outstanding_minor,
        "status": inv.status,
    }


# ---------------------------------------------------------------------------
# Idempotent CSV / XLSX Import (with preview)
# ---------------------------------------------------------------------------


def _parse_import_rows(filename: str, data: bytes) -> list[dict[str, str]]:
    if filename.lower().endswith(".xlsx"):
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        headers = [str(h or "").strip().lower() for h in next(rows_iter, ())]
        out = []
        for row in rows_iter:
            if not any(cell is not None and str(cell).strip() != "" for cell in row):
                continue
            out.append({headers[i]: str(row[i] if row[i] is not None else "").strip() for i in range(len(headers))})
        return out
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    return [
        {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        for row in reader
        if any((v or "").strip() for v in row.values())
    ]


@router.post("/invoices/import")
async def import_invoices(
    file: UploadFile = File(...),
    dry_run: bool = Query(default=False),
    ctx: AuthContext = Depends(require_permission(Permission.EDIT_INVOICE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await file.read()
    filename = file.filename or "import.csv"
    if len(data) == 0 or len(data) > 5 * 1024 * 1024:
        raise bad_request("INVALID_FILE", "CSV/XLSX file must be non-empty and under 5 MB.")

    try:
        rows = _parse_import_rows(filename, data)
    except Exception as exc:
        raise bad_request("PARSE_ERROR", f"Could not parse import file: {exc}") from exc

    org = ctx.organization
    assert org is not None
    imported = 0
    skipped_duplicates = 0
    errors: list[dict[str, Any]] = []
    preview: list[dict[str, Any]] = []

    for idx, row in enumerate(rows, start=2):
        buyer_name = row.get("buyer_name") or row.get("buyer") or row.get("customer") or ""
        inv_no = row.get("invoice_number") or row.get("invoice_no") or ""
        issue_raw = row.get("issue_date") or ""
        due_raw = row.get("due_date") or ""
        total_raw = row.get("total_amount") or row.get("amount") or ""
        curr = (row.get("currency") or org.default_currency).upper()
        po_no = row.get("po_number") or row.get("po_no") or None
        gstin = (row.get("buyer_gstin") or row.get("gstin") or "").upper() or None

        if not (buyer_name and inv_no and issue_raw and due_raw and total_raw):
            errors.append(
                {
                    "row": idx,
                    "error": "Missing required column (buyer_name, invoice_number, issue_date, due_date, total_amount).",
                }
            )
            continue

        try:
            issue_d = date.fromisoformat(issue_raw[:10])
            due_d = date.fromisoformat(due_raw[:10])
            total_minor = decimal_to_minor(total_raw, curr)
            if total_minor <= 0:
                raise ValueError("Amount must be > 0")
        except Exception as exc:
            errors.append({"row": idx, "error": f"Invalid date or amount: {exc}"})
            continue

        existing_buyer = (
            await db.execute(
                select(Buyer).where(
                    Buyer.organization_id == ctx.org_id,
                    func.lower(Buyer.legal_name) == buyer_name.lower(),
                )
            )
        ).scalar_one_or_none()

        is_dup = False
        if existing_buyer:
            dup_inv = (
                await db.execute(
                    select(Invoice.id).where(
                        Invoice.organization_id == ctx.org_id,
                        Invoice.buyer_id == existing_buyer.id,
                        Invoice.invoice_number == inv_no,
                    )
                )
            ).scalar_one_or_none()
            if dup_inv:
                is_dup = True

        preview.append(
            {
                "row": idx,
                "buyer_name": buyer_name,
                "invoice_number": inv_no,
                "issue_date": issue_d.isoformat(),
                "due_date": due_d.isoformat(),
                "total_minor": total_minor,
                "currency": curr,
                "status": "duplicate" if is_dup else "ready",
            }
        )

        if is_dup:
            skipped_duplicates += 1
            continue

        if not dry_run:
            if not existing_buyer:
                existing_buyer = Buyer(
                    id=str(uuid.uuid4()),
                    organization_id=ctx.org_id,
                    legal_name=buyer_name,
                    gstin=gstin,
                )
                db.add(existing_buyer)
                await db.flush()
            inv = Invoice(
                id=str(uuid.uuid4()),
                organization_id=ctx.org_id,
                buyer_id=existing_buyer.id,
                owner_user_id=ctx.user.id,
                invoice_number=inv_no,
                po_number=po_no,
                issue_date=issue_d,
                due_date=due_d,
                due_date_provenance="imported",
                currency=curr,
                subtotal_minor=total_minor,
                tax_minor=0,
                total_minor=total_minor,
                outstanding_minor=total_minor,
                status=derive_invoice_status(
                    current_status="open",
                    outstanding_minor=total_minor,
                    total_minor=total_minor,
                    due_date=due_d,
                    due_soon_window_days=org.due_soon_window_days,
                ),
                source_system="csv_import",
            )
            db.add(inv)
            await record_event(
                db,
                organization_id=ctx.org_id,
                entity_type="invoice",
                entity_id=inv.id,
                event_type="invoice.imported",
                actor_id=ctx.user.id,
                payload={"source_file": filename, "row": idx},
            )
            imported += 1

    if not dry_run:
        await record_audit(
            db,
            organization_id=ctx.org_id,
            actor_id=ctx.user.id,
            action="invoices.imported",
            resource_type="invoice_import",
            after={"file": filename, "imported": imported, "duplicates": skipped_duplicates},
        )
        await db.commit()

    return {
        "dry_run": dry_run,
        "total_rows": len(rows),
        "imported": imported if not dry_run else len([p for p in preview if p["status"] == "ready"]),
        "skipped_duplicates": skipped_duplicates,
        "errors": errors,
        "preview": preview[:50],
    }
