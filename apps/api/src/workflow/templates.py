from src.core.money import format_inr, minor_to_decimal_str

FOLLOWUP_TEMPLATES: dict[str, dict[str, str]] = {
    "gentle_upcoming": {
        "id": "gentle_upcoming",
        "name": "Upcoming due date reminder",
        "tone": "Neutral, courteous",
        "subject": "Upcoming payment reminder: Invoice {invoice_number}",
        "body": (
            "Hello {buyer_contact},\n\n"
            "This is a routine reminder that Invoice {invoice_number} issued on {issue_date} "
            "for {amount} is due on {due_date}.\n\n"
            "Please share the expected payment date or let us know if you need a copy of the "
            "invoice or supporting delivery records.\n\n"
            "Regards,\n{org_name}"
        ),
    },
    "overdue_factual": {
        "id": "overdue_factual",
        "name": "Overdue balance follow-up",
        "tone": "Factual, non-coercive",
        "subject": "Payment follow-up: Invoice {invoice_number} (due {due_date})",
        "body": (
            "Hello {buyer_contact},\n\n"
            "According to our records, Invoice {invoice_number} issued on {issue_date} "
            "with a due date of {due_date} has an outstanding balance of {amount}.\n\n"
            "Could you please confirm the payment schedule or flag any discrepancy or missing "
            "documentation so our teams can reconcile this promptly?\n\n"
            "Regards,\n{org_name}"
        ),
    },
    "evidence_request": {
        "id": "evidence_request",
        "name": "Request acknowledgement / delivery confirmation",
        "tone": "Collaborative",
        "subject": "Confirmation request for Invoice {invoice_number}",
        "body": (
            "Hello {buyer_contact},\n\n"
            "As part of our receivables reconciliation for Invoice {invoice_number} ({amount}, "
            "due {due_date}), could you please confirm receipt/acceptance of the delivered "
            "goods or services at your convenience?\n\n"
            "Thank you.\n{org_name}"
        ),
    },
}


def render_followup_draft(
    *,
    template_id: str,
    org_name: str,
    buyer_name: str,
    buyer_contact: str | None,
    invoice_number: str,
    issue_date: str,
    due_date: str,
    outstanding_minor: int,
    currency: str,
) -> tuple[str, str]:
    tpl = FOLLOWUP_TEMPLATES.get(template_id) or FOLLOWUP_TEMPLATES["overdue_factual"]
    amt = (
        format_inr(outstanding_minor)
        if currency.upper() == "INR"
        else f"{currency.upper()} {minor_to_decimal_str(outstanding_minor, currency)}"
    )
    ctx = {
        "org_name": org_name,
        "buyer_contact": buyer_contact or f"{buyer_name} Accounts Team",
        "invoice_number": invoice_number,
        "issue_date": issue_date,
        "due_date": due_date,
        "amount": amt,
    }
    return tpl["subject"].format(**ctx), tpl["body"].format(**ctx)
