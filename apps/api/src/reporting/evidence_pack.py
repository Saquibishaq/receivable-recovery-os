import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.core.money import format_inr, minor_to_decimal_str
from src.core.security import sha256_hex

DISCLAIMER = (
    "Prepared from records supplied by the workspace; not legal advice; verify before external use."
)


def _fmt_money(amount_minor: int, currency: str) -> str:
    if currency.upper() == "INR":
        return format_inr(amount_minor)
    return f"{currency.upper()} {minor_to_decimal_str(amount_minor, currency)}"


def generate_evidence_pack_zip(
    *,
    organization_name: str,
    invoice: dict[str, Any],
    buyer: dict[str, Any],
    checklist: dict[str, Any],
    timeline: list[dict[str, Any]],
    follow_ups: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    file_blobs: dict[str, bytes],
    version: int,
) -> tuple[bytes, str, dict[str, Any]]:
    """Build a versioned PDF summary + source files + SHA-256 manifest ZIP."""
    exported_at = datetime.now(UTC).isoformat()

    pdf_buf = io.BytesIO()
    doc = SimpleDocTemplate(
        pdf_buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Evidence Pack - {invoice['invoice_number']} (v{version})",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCustom",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#17212B"),
        spaceAfter=4,
    )
    muted_style = ParagraphStyle(
        "MutedCustom",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#66727D"),
        spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "SectionCustom",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1E6A62"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyCustom",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#17212B"),
    )

    story: list[Any] = [
        Paragraph("EVIDENCE PACK — RECEIVABLE RECOVERY OS", muted_style),
        Paragraph(f"Invoice {invoice['invoice_number']} (Pack v{version})", title_style),
        Paragraph(f"Workspace: {organization_name} · Exported: {exported_at}", muted_style),
        Paragraph(f"<b>Disclaimer:</b> {DISCLAIMER}", body_style),
        Spacer(1, 8),
        Paragraph("1. Invoice Summary", section_style),
    ]

    summary_rows = [
        ["Field", "Value", "Source / Provenance"],
        ["Buyer", buyer.get("legal_name", "—"), "Workspace record"],
        ["Buyer GSTIN", buyer.get("gstin") or "Not recorded", "Workspace record"],
        ["Invoice Number", invoice["invoice_number"], invoice.get("source_system", "manual")],
        ["PO Number", invoice.get("po_number") or "Not recorded", "Workspace record"],
        ["Issue Date", str(invoice["issue_date"]), "Invoice record"],
        ["Due Date", str(invoice["due_date"]), invoice.get("due_date_provenance", "manual")],
        [
            "Delivery Date",
            str(invoice.get("delivery_date") or "Not recorded"),
            "Recorded date field",
        ],
        [
            "Acceptance Date",
            str(invoice.get("acceptance_date") or "Not recorded"),
            "Recorded date field",
        ],
        [
            "Total Amount",
            _fmt_money(invoice["total_minor"], invoice["currency"]),
            "Exact minor-unit storage",
        ],
        [
            "Outstanding Balance",
            _fmt_money(invoice["outstanding_minor"], invoice["currency"]),
            "Total minus verified allocations",
        ],
        ["Operational Status", invoice["status"], "Rule-based lifecycle state"],
    ]
    tbl = Table(summary_rows, colWidths=[48 * mm, 68 * mm, 58 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF2F0")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#17212B")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E7E5")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)

    story.append(Paragraph("2. Evidence Completeness Checklist", section_style))
    story.append(
        Paragraph(
            f"Completeness: <b>{checklist['completeness_percent']}%</b> "
            f"({checklist['satisfied_count']}/{checklist['applicable_count']} applicable categories). "
            f"{checklist['disclaimer']}",
            body_style,
        )
    )
    story.append(Spacer(1, 4))
    chk_rows = [["Category", "Status", "Rationale"]]
    for item in checklist["items"]:
        chk_rows.append([item["label"], item["status"].replace("_", " ").title(), item["rationale"]])
    chk_tbl = Table(chk_rows, colWidths=[44 * mm, 32 * mm, 98 * mm])
    chk_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF2F0")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E7E5")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(chk_tbl)

    story.append(Paragraph("3. Evidence Index (Source Files)", section_style))
    if documents:
        doc_rows = [["File Name", "Type", "Category", "SHA-256 (prefix)"]]
        for d in documents:
            doc_rows.append(
                [
                    d["original_name"][:40],
                    d["document_type"],
                    d.get("evidence_type", "—"),
                    d["sha256"][:16] + "…",
                ]
            )
        dtbl = Table(doc_rows, colWidths=[64 * mm, 34 * mm, 38 * mm, 38 * mm])
        dtbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF2F0")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E7E5")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(dtbl)
    else:
        story.append(Paragraph("No source documents linked to this invoice.", body_style))

    story.append(Paragraph("4. Follow-Up Communication Log", section_style))
    if follow_ups:
        for fu in follow_ups:
            story.append(
                Paragraph(
                    f"• <b>{fu['channel'].upper()}</b> to {fu['recipient']} — "
                    f"Approval: {fu['approval_state']}, Delivery: {fu['delivery_status']}<br/>"
                    f"Subject: {fu['subject']}",
                    body_style,
                )
            )
            story.append(Spacer(1, 3))
    else:
        story.append(Paragraph("No follow-ups recorded.", body_style))

    story.append(Paragraph("5. Immutable Event Timeline", section_style))
    if timeline:
        for ev in timeline[:40]:
            story.append(
                Paragraph(
                    f"• {ev['occurred_at']} — <b>{ev['event_type']}</b>",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("No timeline events recorded.", body_style))

    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "Calculation Methodology: Outstanding balance equals invoice total_minor minus the "
            "sum of verified payment allocations in identical currency. No statutory interest or "
            "legal eligibility determination is asserted in this pack.",
            muted_style,
        )
    )

    doc.build(story)
    pdf_bytes = pdf_buf.getvalue()
    pdf_hash = sha256_hex(pdf_bytes)

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "pack_version": version,
        "exported_at_utc": exported_at,
        "organization_name": organization_name,
        "invoice_number": invoice["invoice_number"],
        "disclaimer": DISCLAIMER,
        "files": [
            {
                "archive_path": f"summary_v{version}.pdf",
                "sha256": pdf_hash,
                "size_bytes": len(pdf_bytes),
            }
        ],
    }

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"summary_v{version}.pdf", pdf_bytes)
        for d in documents:
            blob = file_blobs.get(d["id"])
            if blob is not None:
                arc_name = f"source_files/{d['id'][:8]}_{d['original_name']}"
                zf.writestr(arc_name, blob)
                manifest["files"].append(
                    {
                        "archive_path": arc_name,
                        "document_id": d["id"],
                        "evidence_type": d.get("evidence_type"),
                        "sha256": sha256_hex(blob),
                        "size_bytes": len(blob),
                    }
                )
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))

    zip_bytes = zip_buf.getvalue()
    zip_hash = sha256_hex(zip_bytes)
    return zip_bytes, zip_hash, manifest
