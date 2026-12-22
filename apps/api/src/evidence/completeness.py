from datetime import date, timedelta
from typing import Any

from src.models import EvidenceChecklistOverride, EvidenceLink, Invoice

EVIDENCE_CATEGORIES: list[dict[str, str]] = [
    {
        "key": "commercial_basis",
        "label": "Commercial basis",
        "description": "Purchase order, contract, quotation, work order, or agreed scope.",
    },
    {
        "key": "invoice",
        "label": "Tax invoice",
        "description": "Invoice file, number, issue date, taxable/total amount, and currency.",
    },
    {
        "key": "fulfilment",
        "label": "Fulfilment proof",
        "description": "Delivery challan, transport receipt, or service completion record.",
    },
    {
        "key": "acceptance",
        "label": "Acceptance evidence",
        "description": "Signed acknowledgement, buyer email, or portal acceptance record.",
    },
    {
        "key": "communications",
        "label": "Communications",
        "description": "Reminders, buyer responses, dispute notices, or payment commitments.",
    },
    {
        "key": "payment",
        "label": "Payment & reconciliation",
        "description": "Bank statement entry or user-verified payment allocation record.",
    },
]


def derive_invoice_status(
    *,
    current_status: str,
    outstanding_minor: int,
    total_minor: int,
    due_date: date,
    due_soon_window_days: int = 7,
    today: date | None = None,
) -> str:
    """Compute transparent, rule-based operational status without inferring legal default."""
    if current_status in {"archived", "disputed", "draft", "needs_review"}:
        return current_status
    ref = today or date.today()
    if outstanding_minor <= 0:
        return "paid"
    if outstanding_minor < total_minor:
        if due_date < ref:
            return "overdue"
        return "partially_paid"
    if due_date < ref:
        return "overdue"
    if due_date <= ref + timedelta(days=due_soon_window_days):
        return "due_soon"
    return "open"


def evaluate_evidence_checklist(
    *,
    invoice: Invoice,
    links: list[EvidenceLink],
    overrides: list[EvidenceChecklistOverride],
    followup_count: int = 0,
    payment_count: int = 0,
) -> dict[str, Any]:
    """Build operational evidence checklist distinguishing linked, missing, N/A, not reviewed."""
    links_by_cat: dict[str, list[EvidenceLink]] = {}
    for ln in links:
        links_by_cat.setdefault(ln.evidence_type, []).append(ln)

    override_by_cat = {o.category: o for o in overrides}
    items: list[dict[str, Any]] = []
    applicable_total = 0
    satisfied_count = 0

    for cat in EVIDENCE_CATEGORIES:
        key = cat["key"]
        cat_links = links_by_cat.get(key, [])
        confirmed_links = [ln for ln in cat_links if ln.review_state == "confirmed"]
        pending_links = [ln for ln in cat_links if ln.review_state != "confirmed"]
        override = override_by_cat.get(key)

        if override and override.state == "not_applicable":
            status = "not_applicable"
            rationale = override.reason or "Marked not applicable by reviewer."
        elif confirmed_links:
            status = "linked"
            rationale = f"{len(confirmed_links)} confirmed document(s) linked."
            applicable_total += 1
            satisfied_count += 1
        elif key == "communications" and followup_count > 0:
            status = "linked"
            rationale = f"{followup_count} recorded follow-up communication(s)."
            applicable_total += 1
            satisfied_count += 1
        elif key == "payment" and (payment_count > 0 or invoice.outstanding_minor <= 0):
            status = "linked"
            rationale = f"{payment_count} verified payment allocation(s) recorded."
            applicable_total += 1
            satisfied_count += 1
        elif pending_links:
            status = "not_reviewed"
            rationale = f"{len(pending_links)} suggested link(s) awaiting human review."
            applicable_total += 1
        else:
            status = "missing"
            rationale = f"No confirmed {cat['label'].lower()} record attached yet."
            applicable_total += 1

        items.append(
            {
                "category": key,
                "label": cat["label"],
                "description": cat["description"],
                "status": status,
                "rationale": rationale,
                "linked_count": len(confirmed_links),
                "pending_count": len(pending_links),
            }
        )

    pct = int(round((satisfied_count / applicable_total) * 100)) if applicable_total else 100

    # Transparent rule-based flags (no black-box AI risk score)
    flags: list[dict[str, str]] = []
    today = date.today()
    if invoice.outstanding_minor > 0 and invoice.due_date < today and invoice.status != "disputed":
        days_past = (today - invoice.due_date).days
        flags.append(
            {
                "code": "PAST_DUE_DATE",
                "severity": "critical" if days_past >= 30 else "warning",
                "label": f"{days_past} day(s) past due date",
                "rule": (
                    "Invoice due_date is earlier than today and outstanding balance > 0. "
                    "Does not infer legal default."
                ),
            }
        )
    for item in items:
        if item["category"] in {"commercial_basis", "fulfilment", "acceptance"} and item[
            "status"
        ] == "missing":
            flags.append(
                {
                    "code": f"MISSING_{item['category'].upper()}",
                    "severity": "warning",
                    "label": f"Missing {item['label'].lower()}",
                    "rule": (
                        "Operational checklist item has no confirmed link. "
                        "A missing file does not prove non-delivery or non-acceptance."
                    ),
                }
            )
    if invoice.status == "disputed":
        flags.append(
            {
                "code": "DISPUTE_OPEN",
                "severity": "critical",
                "label": "Dispute under review",
                "rule": invoice.dispute_reason or "Marked as disputed by a workspace user.",
            }
        )

    return {
        "completeness_percent": pct,
        "satisfied_count": satisfied_count,
        "applicable_count": applicable_total,
        "disclaimer": (
            "Operational checklist only — not a legal finding. A missing file does not prove "
            "non-delivery; a document does not automatically prove legal acceptance."
        ),
        "items": items,
        "flags": flags,
    }
