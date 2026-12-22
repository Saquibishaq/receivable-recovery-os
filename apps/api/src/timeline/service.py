import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import canonical_json_hash
from src.models import AuditLog, BusinessEvent


async def record_audit(
    db: AsyncSession,
    *,
    organization_id: str,
    actor_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    request_id: str | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    before_hash = (
        canonical_json_hash(json.dumps(before, sort_keys=True, default=str))
        if before is not None
        else None
    )
    after_hash = canonical_json_hash(json.dumps(after or {}, sort_keys=True, default=str))
    entry = AuditLog(
        organization_id=organization_id,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        request_id=request_id,
        before_hash=before_hash,
        after_hash=after_hash,
        metadata_json=metadata or {},
    )
    db.add(entry)
    return entry


async def record_event(
    db: AsyncSession,
    *,
    organization_id: str,
    entity_type: str,
    entity_id: str,
    event_type: str,
    actor_id: str | None,
    payload: dict[str, Any] | None = None,
    source_ref: str | None = None,
    occurred_at: datetime | None = None,
) -> BusinessEvent:
    ev = BusinessEvent(
        organization_id=organization_id,
        entity_type=entity_type,
        entity_id=entity_id,
        event_type=event_type,
        occurred_at=occurred_at or datetime.now(UTC),
        actor_id=actor_id,
        payload=payload or {},
        source_ref=source_ref,
    )
    db.add(ev)
    return ev
