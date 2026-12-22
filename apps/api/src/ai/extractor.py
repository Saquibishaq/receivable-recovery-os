import io
import re
import shutil
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any

import pdfplumber
from pydantic import BaseModel, Field

from src.core.security import canonical_json_hash


class FieldSource(BaseModel):
    page: int = 1
    quote: str | None = None


class ExtractedField(BaseModel):
    value: str | None = None
    currency: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source: FieldSource = Field(default_factory=FieldSource)


class ExtractionOutput(BaseModel):
    document_type: str = "unknown"
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    model_version: str = "deterministic-local/v1"
    prompt_version: str = "rule-extractor-v1"
    schema_version: str = "1.0"
    overall_confidence: float = 0.0
    page_count: int = 1


def extract_text_pages(data: bytes, mime_type: str) -> tuple[list[tuple[int, str]], list[str]]:
    """Extract per-page text safely using pdfplumber (MIT) with Tesseract OCR fallback."""
    warnings: list[str] = []
    pages: list[tuple[int, str]] = []

    if mime_type == "application/pdf":
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                for idx, page in enumerate(pdf.pages, start=1):
                    text = page.extract_text() or ""
                    pages.append((idx, text))
        except Exception:
            warnings.append("PDF text layer could not be parsed cleanly.")

        # If digital text is sparse and tesseract + gs are available, run OCR fallback
        total_chars = sum(len(t.strip()) for _, t in pages)
        if total_chars < 40 and shutil.which("tesseract") and shutil.which("gs"):
            try:
                with tempfile.TemporaryDirectory() as tmpdir:
                    pdf_path = Path(tmpdir) / "doc.pdf"
                    img_prefix = Path(tmpdir) / "page"
                    pdf_path.write_bytes(data)
                    subprocess.run(
                        [
                            "gs",
                            "-dNOPAUSE",
                            "-dBATCH",
                            "-dSAFER",
                            "-sDEVICE=png16m",
                            "-r200",
                            f"-sOutputFile={img_prefix}-%03d.png",
                            str(pdf_path),
                        ],
                        check=True,
                        capture_output=True,
                        timeout=30,
                    )
                    ocr_pages: list[tuple[int, str]] = []
                    for idx, img_path in enumerate(sorted(Path(tmpdir).glob("page-*.png")), 1):
                        res = subprocess.run(
                            ["tesseract", str(img_path), "stdout", "--psm", "6"],
                            check=True,
                            capture_output=True,
                            text=True,
                            timeout=30,
                        )
                        ocr_pages.append((idx, res.stdout))
                    if ocr_pages:
                        pages = ocr_pages
                        warnings.append("Extracted via local Tesseract OCR fallback; verify carefully.")
            except Exception:
                warnings.append("Local OCR fallback failed; please enter or review fields manually.")
    elif mime_type in {"image/png", "image/jpeg"}:
        if shutil.which("tesseract"):
            try:
                suffix = ".png" if mime_type == "image/png" else ".jpg"
                with tempfile.TemporaryDirectory() as tmpdir:
                    img_path = Path(tmpdir) / f"upload{suffix}"
                    img_path.write_bytes(data)
                    res = subprocess.run(
                        ["tesseract", str(img_path), "stdout", "--psm", "6"],
                        check=True,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    pages = [(1, res.stdout)]
                    warnings.append("Extracted via local Tesseract OCR; verify every field.")
            except Exception:
                warnings.append("OCR could not read image; manual review required.")
        else:
            warnings.append("Tesseract not installed; manual field review required.")
    elif mime_type == "text/csv":
        pages = [(1, data.decode("utf-8", errors="replace")[:20000])]
    else:
        warnings.append("No automatic text extraction for this file type.")

    return pages or [(1, "")], warnings


_DOC_TYPE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("purchase_order", re.compile(r"\bpurchase\s+order\b|\bp\.?o\.?\s*no", re.I)),
    ("delivery_challan", re.compile(r"\bdelivery\s+challan\b|\bdispatch\s+note\b|\blr\s*no", re.I)),
    ("acceptance_record", re.compile(r"\bacceptance\b|\backnowledg(e)?ment\b|\bcompletion\s+cert", re.I)),
    ("payment_receipt", re.compile(r"\bpayment\s+receipt\b|\butr\b|\bremittance\b", re.I)),
    ("invoice", re.compile(r"\btax\s+invoice\b|\binvoice\s*(no|number|#)", re.I)),
]


def _classify_doc(full_text: str) -> tuple[str, float]:
    for dtype, pattern in _DOC_TYPE_PATTERNS:
        if pattern.search(full_text):
            return dtype, 0.82
    return "unknown", 0.30


def _find_match(
    pages: list[tuple[int, str]], pattern: re.Pattern[str]
) -> tuple[str, int, str] | None:
    for page_num, text in pages:
        m = pattern.search(text)
        if m:
            line_start = max(0, text.rfind("\n", 0, m.start()) + 1)
            line_end = text.find("\n", m.end())
            if line_end == -1:
                line_end = len(text)
            quote = text[line_start:line_end].strip()[:180]
            return m.group(1).strip(), page_num, quote
    return None


def _normalize_date(raw: str) -> str:
    raw = raw.strip()
    m_iso = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", raw)
    if m_iso:
        return f"{int(m_iso.group(1)):04d}-{int(m_iso.group(2)):02d}-{int(m_iso.group(3)):02d}"
    m_dmy = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", raw)
    if m_dmy:
        d, mo, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    return raw


def run_deterministic_extraction(data: bytes, mime_type: str) -> tuple[ExtractionOutput, str]:
    """Schema-constrained local extractor with page/quote provenance."""
    pages, warnings = extract_text_pages(data, mime_type)
    full_text = "\n".join(text for _, text in pages)
    doc_type, type_conf = _classify_doc(full_text)

    fields: dict[str, ExtractedField] = {}
    confs: list[float] = [type_conf]

    inv_match = _find_match(
        pages,
        re.compile(r"(?:invoice\s*(?:no|number|#)|inv\s*no)[:\s#-]*([A-Z0-9][A-Z0-9/\-]{2,32})", re.I),
    )
    if inv_match:
        val, pg, q = inv_match
        fields["invoice_number"] = ExtractedField(
            value=val, confidence=0.88, source=FieldSource(page=pg, quote=q)
        )
        confs.append(0.88)

    po_match = _find_match(
        pages,
        re.compile(r"(?:p\.?o\.?\s*(?:no|number|#)|purchase\s+order\s*#?)[:\s#-]*([A-Z0-9][A-Z0-9/\-]{2,32})", re.I),
    )
    if po_match:
        val, pg, q = po_match
        fields["po_number"] = ExtractedField(
            value=val, confidence=0.84, source=FieldSource(page=pg, quote=q)
        )
        confs.append(0.84)

    date_match = _find_match(
        pages,
        re.compile(
            r"(?:invoice\s+date|date)[:\s]*(\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{4}[-/]\d{1,2}[-/]\d{1,2})",
            re.I,
        ),
    )
    if date_match:
        val, pg, q = date_match
        fields["invoice_date"] = ExtractedField(
            value=_normalize_date(val), confidence=0.82, source=FieldSource(page=pg, quote=q)
        )
        confs.append(0.82)

    due_match = _find_match(
        pages,
        re.compile(
            r"(?:due\s+date)[:\s]*(\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{4}[-/]\d{1,2}[-/]\d{1,2})",
            re.I,
        ),
    )
    if due_match:
        val, pg, q = due_match
        fields["due_date"] = ExtractedField(
            value=_normalize_date(val), confidence=0.80, source=FieldSource(page=pg, quote=q)
        )
        confs.append(0.80)

    gstin_match = _find_match(
        pages,
        re.compile(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1})\b"),
    )
    if gstin_match:
        val, pg, q = gstin_match
        fields["gstin"] = ExtractedField(
            value=val, confidence=0.90, source=FieldSource(page=pg, quote=q)
        )
        confs.append(0.90)

    amt_match = _find_match(
        pages,
        re.compile(
            r"(?:grand\s+total|total\s+amount|amount\s+due|invoice\s+total)[:\s]*(?:INR|Rs\.?|₹)?\s*([0-9,]+(?:\.\d{1,2})?)",
            re.I,
        ),
    )
    if amt_match:
        raw_amt, pg, q = amt_match
        try:
            normalized = str(Decimal(raw_amt.replace(",", "")).quantize(Decimal("0.01")))
            fields["total_amount"] = ExtractedField(
                value=normalized,
                currency="INR",
                confidence=0.84,
                source=FieldSource(page=pg, quote=q),
            )
            confs.append(0.84)
        except Exception:
            warnings.append("Detected total amount could not be normalized cleanly.")

    if not fields:
        warnings.append("No structured fields detected automatically. Please fill in during review.")

    overall = round(sum(confs) / len(confs), 2) if confs else 0.0
    output = ExtractionOutput(
        document_type=doc_type,
        fields=fields,
        warnings=warnings,
        model_version="deterministic-local/v1",
        prompt_version="rule-extractor-v1",
        schema_version="1.0",
        overall_confidence=overall,
        page_count=len(pages),
    )
    out_hash = canonical_json_hash(output.model_dump_json())
    return output, out_hash


def suggest_invoice_matches(
    extraction_output: dict[str, Any], invoices: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Deterministic ranked match suggestions with explicit rationale (never auto-merged)."""
    fields = extraction_output.get("fields", {})
    inv_no = (fields.get("invoice_number") or {}).get("value") or ""
    po_no = (fields.get("po_number") or {}).get("value") or ""
    gstin = (fields.get("gstin") or {}).get("value") or ""

    suggestions: list[dict[str, Any]] = []
    for inv in invoices:
        score = 0
        reasons: list[str] = []
        if inv_no and inv["invoice_number"].lower() == inv_no.lower():
            score += 60
            reasons.append(f"Invoice number matches '{inv_no}'")
        if po_no and inv.get("po_number") and inv["po_number"].lower() == po_no.lower():
            score += 35
            reasons.append(f"PO number matches '{po_no}'")
        if gstin and inv.get("buyer_gstin") and inv["buyer_gstin"].upper() == gstin.upper():
            score += 20
            reasons.append(f"Buyer GSTIN matches '{gstin}'")
        if score > 0:
            suggestions.append(
                {
                    "invoice_id": inv["id"],
                    "invoice_number": inv["invoice_number"],
                    "buyer_name": inv.get("buyer_name", ""),
                    "score": min(100, score),
                    "reasons": reasons,
                }
            )
    suggestions.sort(key=lambda x: x["score"], reverse=True)
    return suggestions[:5]
