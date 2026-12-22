from datetime import date, timedelta

import pytest

from src.ai.extractor import suggest_invoice_matches
from src.core.money import decimal_to_minor, format_inr, minor_to_decimal_str
from src.core.rbac import Permission, has_permission
from src.evidence.completeness import derive_invoice_status, evaluate_evidence_checklist
from src.models import EvidenceChecklistOverride, EvidenceLink, Invoice
from src.reporting.evidence_pack import DISCLAIMER, generate_evidence_pack_zip


def test_money_exact_arithmetic() -> None:
    assert decimal_to_minor("125000.50", "INR") == 12500050
    assert decimal_to_minor("1,25,000.00", "INR") == 12500000
    assert minor_to_decimal_str(12500050, "INR") == "125000.50"
    assert format_inr(12500050) == "₹1,25,000.50"
    assert format_inr(500) == "₹5.00"
    with pytest.raises(ValueError):
        decimal_to_minor(125.50, "INR")  # floats strictly rejected


def test_rbac_permissions() -> None:
    assert has_permission("owner", Permission.MANAGE_INTEGRATIONS)
    assert not has_permission("admin", Permission.MANAGE_INTEGRATIONS)
    assert has_permission("finance_manager", Permission.APPROVE_FOLLOWUP)
    assert not has_permission("operator", Permission.APPROVE_FOLLOWUP)
    assert has_permission("operator", Permission.UPLOAD_DOCUMENTS)
    assert not has_permission("viewer", Permission.EDIT_INVOICE)
    assert has_permission("viewer", Permission.VIEW_AUDIT_LOG)


def test_derive_invoice_status() -> None:
    today = date(2026, 12, 22)
    assert (
        derive_invoice_status(
            current_status="open",
            outstanding_minor=0,
            total_minor=1000,
            due_date=today - timedelta(days=10),
            today=today,
        )
        == "paid"
    )
    assert (
        derive_invoice_status(
            current_status="open",
            outstanding_minor=500,
            total_minor=1000,
            due_date=today + timedelta(days=20),
            today=today,
        )
        == "partially_paid"
    )
    assert (
        derive_invoice_status(
            current_status="open",
            outstanding_minor=1000,
            total_minor=1000,
            due_date=today + timedelta(days=3),
            due_soon_window_days=7,
            today=today,
        )
        == "due_soon"
    )
    assert (
        derive_invoice_status(
            current_status="open",
            outstanding_minor=1000,
            total_minor=1000,
            due_date=today - timedelta(days=1),
            today=today,
        )
        == "overdue"
    )
    assert (
        derive_invoice_status(
            current_status="disputed",
            outstanding_minor=1000,
            total_minor=1000,
            due_date=today - timedelta(days=10),
            today=today,
        )
        == "disputed"
    )


def test_evidence_checklist_distinguishes_states() -> None:
    inv = Invoice(
        id="inv-1",
        organization_id="org-1",
        buyer_id="buyer-1",
        invoice_number="INV-101",
        issue_date=date(2026, 11, 1),
        due_date=date(2026, 12, 1),
        currency="INR",
        total_minor=100000,
        outstanding_minor=100000,
        status="overdue",
    )
    links = [
        EvidenceLink(
            id="ln-1",
            organization_id="org-1",
            document_id="doc-1",
            entity_type="invoice",
            entity_id="inv-1",
            evidence_type="invoice",
            review_state="confirmed",
        ),
        EvidenceLink(
            id="ln-2",
            organization_id="org-1",
            document_id="doc-2",
            entity_type="invoice",
            entity_id="inv-1",
            evidence_type="fulfilment",
            review_state="suggested",
        ),
    ]
    overrides = [
        EvidenceChecklistOverride(
            id="ov-1",
            organization_id="org-1",
            invoice_id="inv-1",
            category="commercial_basis",
            state="not_applicable",
            reason="Verbal repeat order",
        )
    ]
    res = evaluate_evidence_checklist(invoice=inv, links=links, overrides=overrides)
    by_cat = {i["category"]: i["status"] for i in res["items"]}
    assert by_cat["invoice"] == "linked"
    assert by_cat["fulfilment"] == "not_reviewed"
    assert by_cat["commercial_basis"] == "not_applicable"
    assert by_cat["acceptance"] == "missing"
    assert any(f["code"] == "MISSING_ACCEPTANCE" for f in res["flags"])


def test_match_suggestions() -> None:
    ext = {
        "fields": {
            "invoice_number": {"value": "INV-1042"},
            "po_number": {"value": "PO-99"},
        }
    }
    invs = [
        {
            "id": "1",
            "invoice_number": "INV-1042",
            "po_number": "PO-99",
            "buyer_name": "Acme",
            "buyer_gstin": None,
        },
        {
            "id": "2",
            "invoice_number": "INV-2000",
            "po_number": None,
            "buyer_name": "Beta",
            "buyer_gstin": None,
        },
    ]
    matches = suggest_invoice_matches(ext, invs)
    assert len(matches) == 1
    assert matches[0]["invoice_id"] == "1"
    assert matches[0]["score"] == 95


def test_evidence_pack_zip_contains_manifest_and_disclaimer() -> None:
    zip_bytes, zip_hash, manifest = generate_evidence_pack_zip(
        organization_name="Test Manufacturing Pvt Ltd",
        invoice={
            "invoice_number": "INV-1042",
            "po_number": "PO-55",
            "issue_date": "2026-10-01",
            "due_date": "2026-10-31",
            "due_date_provenance": "imported",
            "total_minor": 12500000,
            "outstanding_minor": 12500000,
            "currency": "INR",
            "status": "overdue",
            "source_system": "manual",
        },
        buyer={"legal_name": "Buyer Corp", "gstin": "27ABCDE1234F1Z5"},
        checklist={
            "completeness_percent": 33,
            "satisfied_count": 2,
            "applicable_count": 6,
            "disclaimer": "Operational checklist only.",
            "items": [
                {"label": "Tax invoice", "status": "linked", "rationale": "1 doc"},
            ],
        },
        timeline=[{"occurred_at": "2026-10-01T00:00:00Z", "event_type": "invoice.created"}],
        follow_ups=[],
        documents=[],
        file_blobs={},
        version=1,
    )
    assert len(zip_bytes) > 500
    assert len(zip_hash) == 64
    assert manifest["disclaimer"] == DISCLAIMER
    assert manifest["pack_version"] == 1
