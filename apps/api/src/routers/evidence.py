import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai.extractor import run_deterministic_extraction, suggest_invoice_matches
from src.core.database import get_db
from src.core.deps import AuthContext, require_permission
from src.core.errors import bad_request, forbidden, not_found
from src.core.rbac import Permission
from src.core.security import (
    canonical_json_hash,
    create_signed_download_token,
    sha256_hex,
    verify_signed_download_token,
)
from src.evidence.storage import get_storage, sanitize_filename, validate_upload_bytes
from src.models import (
    Buyer,
    Document,
    DocumentVersion,
    EvidenceChecklistOverride,
    EvidenceLink,
    Extraction,
    Invoice,
)
from src.timeline.service import record_audit, record_event

router = APIRouter(tags=["evidence"])


class ReviewExtractionRequest(BaseModel):
    document_type: str | None = None
    reviewed_fields: dict


class CreateEvidenceLinkRequest(BaseModel):
    document_id: str
    invoice_id: str
    evidence_type: str
    match_rationale: str | None = None


class ChecklistOverrideRequest(BaseModel):
    category: str
    state: str  # not_applicable | clear
    reason: str | None = None


@router.get("/documents")
async def list_documents(
    status: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = select(Document).where(Document.organization_id == ctx.org_id)
    if status and status != "all":
        stmt = stmt.where(Document.extraction_status == status)
    docs = (await db.execute(stmt.order_by(Document.created_at.desc()))).scalars().all()

    invoices_rows = (
        await db.execute(
            select(Invoice, Buyer.legal_name, Buyer.gstin)
            .join(Buyer, Buyer.id == Invoice.buyer_id)
            .where(Invoice.organization_id == ctx.org_id)
        )
    ).all()
    inv_candidates = [
        {
            "id": i.id,
            "invoice_number": i.invoice_number,
            "po_number": i.po_number,
            "buyer_name": bn,
            "buyer_gstin": bg,
        }
        for i, bn, bg in invoices_rows
    ]

    result = []
    for doc in docs:
        latest_ext = (
            await db.execute(
                select(Extraction)
                .where(
                    Extraction.organization_id == ctx.org_id,
                    Extraction.document_id == doc.id,
                )
                .order_by(Extraction.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        links = (
            await db.execute(
                select(EvidenceLink).where(
                    EvidenceLink.organization_id == ctx.org_id,
                    EvidenceLink.document_id == doc.id,
                )
            )
        ).scalars().all()
        suggestions = (
            suggest_invoice_matches(latest_ext.output_json, inv_candidates)
            if latest_ext and not links
            else []
        )
        result.append(
            {
                "id": doc.id,
                "original_name": doc.original_name,
                "mime_type": doc.mime_type,
                "size_bytes": doc.size_bytes,
                "sha256": doc.sha256,
                "document_type": doc.document_type,
                "extraction_status": doc.extraction_status,
                "malware_scan_state": doc.malware_scan_state,
                "duplicate_of_document_id": doc.duplicate_of_document_id,
                "page_count": doc.page_count,
                "created_at": doc.created_at.isoformat(),
                "linked_count": len(links),
                "extraction": {
                    "id": latest_ext.id,
                    "model_version": latest_ext.model_version,
                    "schema_version": latest_ext.schema_version,
                    "confidence": latest_ext.confidence,
                    "status": latest_ext.status,
                    "output_json": latest_ext.output_json,
                }
                if latest_ext
                else None,
                "match_suggestions": suggestions,
            }
        )
    return result


@router.post("/documents/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_permission(Permission.UPLOAD_DOCUMENTS)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw_bytes = await file.read()
    orig_name = sanitize_filename(file.filename or "document.pdf")
    try:
        validated_mime, scan_state = validate_upload_bytes(
            filename=orig_name,
            content_type=file.content_type or "",
            data=raw_bytes,
        )
    except ValueError as exc:
        raise bad_request("INVALID_UPLOAD", str(exc)) from exc

    digest = sha256_hex(raw_bytes)
    dup = (
        await db.execute(
            select(Document.id)
            .where(Document.organization_id == ctx.org_id, Document.sha256 == digest)
            .limit(1)
        )
    ).scalar_one_or_none()

    doc_id = str(uuid.uuid4())
    storage_key = f"{ctx.org_id}/documents/{doc_id}_{orig_name}"
    get_storage().put_bytes(key=storage_key, data=raw_bytes)

    # Run deterministic schema-constrained extraction (local-only, zero external data egress)
    ext_output, out_hash = run_deterministic_extraction(raw_bytes, validated_mime)

    doc = Document(
        id=doc_id,
        organization_id=ctx.org_id,
        storage_key=storage_key,
        original_name=orig_name,
        mime_type=validated_mime,
        size_bytes=len(raw_bytes),
        sha256=digest,
        document_type=ext_output.document_type,
        extraction_status="needs_review",
        malware_scan_state=scan_state,
        duplicate_of_document_id=dup,
        page_count=ext_output.page_count,
        uploaded_by=ctx.user.id,
    )
    db.add(doc)
    db.add(
        DocumentVersion(
            id=str(uuid.uuid4()),
            organization_id=ctx.org_id,
            document_id=doc.id,
            version=1,
            storage_key=storage_key,
            sha256=digest,
        )
    )
    extraction = Extraction(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        document_id=doc.id,
        model_version=ext_output.model_version,
        prompt_version=ext_output.prompt_version,
        schema_version=ext_output.schema_version,
        output_json=ext_output.model_dump(),
        output_hash=out_hash,
        confidence=ext_output.overall_confidence,
        status="needs_review",
    )
    db.add(extraction)
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="document.uploaded",
        resource_type="document",
        resource_id=doc.id,
        after={"sha256": digest, "document_type": doc.document_type, "duplicate": bool(dup)},
    )
    await db.commit()
    return {
        "id": doc.id,
        "original_name": doc.original_name,
        "document_type": doc.document_type,
        "extraction_status": doc.extraction_status,
        "malware_scan_state": doc.malware_scan_state,
        "duplicate_of_document_id": dup,
        "sha256": digest,
        "extraction": extraction.output_json,
    }


@router.post("/documents/{document_id}/review")
async def review_document_extraction(
    document_id: str,
    payload: ReviewExtractionRequest,
    ctx: AuthContext = Depends(require_permission(Permission.REVIEW_EXTRACTION)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not doc:
        raise not_found("document")

    if payload.document_type:
        doc.document_type = payload.document_type
    doc.extraction_status = "reviewed"

    # Append a new versioned reviewed extraction (never erase AI history)
    import json

    reviewed_json = {
        "document_type": doc.document_type,
        "fields": payload.reviewed_fields,
        "warnings": [],
        "model_version": "human-reviewed/v1",
        "prompt_version": "human-review",
        "schema_version": "1.0",
    }
    ext = Extraction(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        document_id=doc.id,
        model_version="human-reviewed/v1",
        prompt_version="human-review",
        schema_version="1.0",
        output_json=reviewed_json,
        output_hash=canonical_json_hash(json.dumps(reviewed_json, sort_keys=True)),
        confidence=1.0,
        status="reviewed",
        reviewed_by=ctx.user.id,
        reviewed_at=datetime.now(UTC),
    )
    db.add(ext)
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="extraction.reviewed",
        resource_type="document",
        resource_id=doc.id,
        after={"document_type": doc.document_type, "extraction_id": ext.id},
    )
    await db.commit()
    return {"document_id": doc.id, "extraction_status": "reviewed", "extraction_id": ext.id}


@router.get("/documents/{document_id}/download-url")
async def get_document_download_url(
    document_id: str,
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not doc:
        raise not_found("document")
    token, exp = create_signed_download_token(
        resource_type="document",
        resource_id=doc.id,
        organization_id=ctx.org_id,
    )
    return {
        "url": f"/api/v1/documents/{doc.id}/download?token={token}",
        "expires_at": exp,
    }


@router.get("/documents/{document_id}/download")
async def download_document(
    document_id: str,
    token: str = Query(...),
    ctx: AuthContext = Depends(require_permission(Permission.VIEW_FINANCIALS)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if not verify_signed_download_token(
        token=token,
        resource_type="document",
        resource_id=document_id,
        organization_id=ctx.org_id,
    ):
        raise forbidden("Download link is invalid or expired.")
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not doc:
        raise not_found("document")
    data = get_storage().get_bytes(key=doc.storage_key)
    return Response(
        content=data,
        media_type=doc.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{doc.original_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/evidence-links", status_code=201)
async def create_evidence_link(
    payload: CreateEvidenceLinkRequest,
    ctx: AuthContext = Depends(require_permission(Permission.LINK_EVIDENCE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    doc = (
        await db.execute(
            select(Document).where(
                Document.id == payload.document_id, Document.organization_id == ctx.org_id
            )
        )
    ).scalar_one_or_none()
    if not doc:
        raise not_found("document")
    inv = (
        await db.execute(
            select(Invoice).where(
                Invoice.id == payload.invoice_id, Invoice.organization_id == ctx.org_id
            )
        )
    ).scalar_one_or_none()
    if not inv:
        raise not_found("invoice")

    link = EvidenceLink(
        id=str(uuid.uuid4()),
        organization_id=ctx.org_id,
        document_id=doc.id,
        entity_type="invoice",
        entity_id=inv.id,
        evidence_type=payload.evidence_type,
        review_state="confirmed",
        match_rationale=payload.match_rationale or "Manually confirmed by workspace user.",
        linked_by=ctx.user.id,
    )
    db.add(link)
    await record_event(
        db,
        organization_id=ctx.org_id,
        entity_type="invoice",
        entity_id=inv.id,
        event_type="evidence.linked",
        actor_id=ctx.user.id,
        payload={"document_name": doc.original_name, "evidence_type": payload.evidence_type},
    )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="evidence.linked",
        resource_type="evidence_link",
        resource_id=link.id,
        after={"document_id": doc.id, "invoice_id": inv.id, "evidence_type": payload.evidence_type},
    )
    await db.commit()
    return {
        "id": link.id,
        "document_id": doc.id,
        "invoice_id": inv.id,
        "evidence_type": link.evidence_type,
        "review_state": link.review_state,
    }


@router.post("/invoices/{invoice_id}/checklist-override")
async def override_checklist_item(
    invoice_id: str,
    payload: ChecklistOverrideRequest,
    ctx: AuthContext = Depends(require_permission(Permission.LINK_EVIDENCE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    inv = (
        await db.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.organization_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not inv:
        raise not_found("invoice")

    existing = (
        await db.execute(
            select(EvidenceChecklistOverride).where(
                EvidenceChecklistOverride.organization_id == ctx.org_id,
                EvidenceChecklistOverride.invoice_id == inv.id,
                EvidenceChecklistOverride.category == payload.category,
            )
        )
    ).scalar_one_or_none()

    if payload.state == "clear":
        if existing:
            await db.delete(existing)
    elif existing:
        existing.state = payload.state
        existing.reason = payload.reason
        existing.updated_by = ctx.user.id
        existing.updated_at = datetime.now(UTC)
    else:
        db.add(
            EvidenceChecklistOverride(
                id=str(uuid.uuid4()),
                organization_id=ctx.org_id,
                invoice_id=inv.id,
                category=payload.category,
                state=payload.state,
                reason=payload.reason,
                updated_by=ctx.user.id,
            )
        )
    await record_audit(
        db,
        organization_id=ctx.org_id,
        actor_id=ctx.user.id,
        action="checklist.override",
        resource_type="invoice",
        resource_id=inv.id,
        after=payload.model_dump(),
    )
    await db.commit()
    return {"status": "updated", "category": payload.category, "state": payload.state}
