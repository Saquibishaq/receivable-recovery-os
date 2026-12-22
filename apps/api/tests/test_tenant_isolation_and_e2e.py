import io
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.core.database import Base, get_db
from src.main import app

TEST_DB_URL = "postgresql+asyncpg://bhatsakib@localhost:5432/receivable_recovery_os_test"


@pytest.mark.asyncio
async def test_full_journey_and_cross_tenant_isolation() -> None:
    test_engine = create_async_engine(TEST_DB_URL, future=True)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    TestSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False)

    async def override_get_db():
        async with TestSessionLocal() as s:
            yield s

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)

    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client_a, AsyncClient(
            transport=transport, base_url="http://test"
        ) as client_b:
            suffix = uuid.uuid4().hex[:6]

            # 1. Signup Org A and Org B
            r = await client_a.post(
                "/api/v1/auth/signup",
                json={
                    "email": f"owner_a_{suffix}@example.com",
                    "password": "StrongPassword123!",
                    "display_name": "Owner A",
                    "organization_name": "Alpha Precision Engineering",
                },
            )
            assert r.status_code == 201, r.text

            r = await client_b.post(
                "/api/v1/auth/signup",
                json={
                    "email": f"owner_b_{suffix}@example.com",
                    "password": "StrongPassword123!",
                    "display_name": "Owner B",
                    "organization_name": "Beta Logistics LLP",
                },
            )
            assert r.status_code == 201, r.text

            # 2. Org A creates buyer & invoice
            r = await client_a.post(
                "/api/v1/buyers",
                json={
                    "legal_name": "Bharat Components Pvt Ltd",
                    "gstin": "27AABCB1234C1Z1",
                    "contact_email": "ap@bharatcomponents.example",
                },
            )
            assert r.status_code == 201, r.text
            buyer_a_id = r.json()["id"]

            r = await client_a.post(
                "/api/v1/invoices",
                json={
                    "buyer_id": buyer_a_id,
                    "invoice_number": "ALP-2026-001",
                    "po_number": "PO-778",
                    "issue_date": "2026-10-01",
                    "due_date": "2026-11-15",
                    "total_amount": "125000.00",
                    "currency": "INR",
                },
            )
            assert r.status_code == 201, r.text
            inv_a_id = r.json()["id"]
            assert r.json()["outstanding_minor"] == 12500000

            # 3. Idempotent CSV import (dry_run + commit + re-run)
            csv_data = (
                b"buyer_name,invoice_number,issue_date,due_date,total_amount,currency,po_number\n"
                b"Sunrise Traders,ALP-2026-002,2026-11-01,2026-12-28,45000.00,INR,PO-779\n"
            )
            r = await client_a.post(
                "/api/v1/invoices/import?dry_run=true",
                files={"file": ("invoices.csv", io.BytesIO(csv_data), "text/csv")},
            )
            assert r.status_code == 200
            assert r.json()["imported"] == 1

            r = await client_a.post(
                "/api/v1/invoices/import?dry_run=false",
                files={"file": ("invoices.csv", io.BytesIO(csv_data), "text/csv")},
            )
            assert r.status_code == 200
            assert r.json()["imported"] == 1

            r = await client_a.post(
                "/api/v1/invoices/import?dry_run=false",
                files={"file": ("invoices.csv", io.BytesIO(csv_data), "text/csv")},
            )
            assert r.status_code == 200
            assert r.json()["imported"] == 0
            assert r.json()["skipped_duplicates"] == 1

            # 4. Upload document & link evidence
            csv_doc = b"Tax Invoice\nInvoice No: ALP-2026-001\nPO No: PO-778\nTotal Amount: 125000.00\n"
            r = await client_a.post(
                "/api/v1/documents/upload",
                files={"file": ("inv_001.csv", io.BytesIO(csv_doc), "text/csv")},
            )
            assert r.status_code == 201, r.text
            doc_a_id = r.json()["id"]
            assert r.json()["malware_scan_state"] == "basic_validated"

            r = await client_a.post(
                "/api/v1/evidence-links",
                json={
                    "document_id": doc_a_id,
                    "invoice_id": inv_a_id,
                    "evidence_type": "invoice",
                },
            )
            assert r.status_code == 201, r.text

            # 5. Follow-up draft -> requires explicit approval before manual send
            r = await client_a.post(
                f"/api/v1/invoices/{inv_a_id}/follow-ups/draft",
                json={"template_id": "overdue_factual"},
            )
            assert r.status_code == 201
            fu_id = r.json()["id"]

            r = await client_a.post(
                f"/api/v1/follow-ups/{fu_id}/record-outcome",
                json={"outcome_note": "Tried before approval"},
            )
            assert r.status_code == 400

            r = await client_a.post(
                f"/api/v1/follow-ups/{fu_id}/approve",
                json={"decision": "approved", "note": "Verified amount and tone"},
            )
            assert r.status_code == 200

            r = await client_a.post(
                f"/api/v1/follow-ups/{fu_id}/record-outcome",
                json={"outcome_note": "Sent via business email; awaiting reply"},
            )
            assert r.status_code == 200
            assert r.json()["delivery_status"] == "manual_sent"

            # 6. Evidence pack generation & authorized download
            r = await client_a.post(
                "/api/v1/evidence-packs",
                json={"invoice_id": inv_a_id},
            )
            assert r.status_code == 201, r.text
            dl_url = r.json()["download_url"]
            pack_id = r.json()["id"]

            r = await client_a.get(dl_url)
            assert r.status_code == 200
            assert r.headers["content-type"] == "application/zip"

            # 7. ADVERSARIAL CROSS-TENANT ISOLATION CHECKS
            assert (await client_b.get(f"/api/v1/invoices/{inv_a_id}")).status_code == 404
            assert (await client_b.get(f"/api/v1/buyers/{buyer_a_id}")).status_code == 404
            assert (await client_b.get(f"/api/v1/documents/{doc_a_id}/download-url")).status_code == 404
            assert (await client_b.get(dl_url)).status_code == 403
            assert (
                await client_b.post(
                    "/api/v1/evidence-packs", json={"invoice_id": inv_a_id}
                )
            ).status_code == 404
            assert (
                await client_b.post(
                    f"/api/v1/follow-ups/{fu_id}/approve", json={"decision": "approved"}
                )
            ).status_code == 404
            assert (await client_b.get("/api/v1/receivables")).json()["total"] == 0
            assert (await client_b.get("/api/v1/audit-log")).status_code == 200
            assert not any(
                a["resource_id"] in {inv_a_id, doc_a_id, pack_id}
                for a in (await client_b.get("/api/v1/audit-log")).json()
            )
    finally:
        app.dependency_overrides.clear()
        await test_engine.dispose()
