"""The public checklist version used by API, reminders and MCP."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from anbudsklar.contracts import Checklist
from anbudsklar.models import ChecklistRecord

PUBLISHED = "published"


def checklist_payload(record: ChecklistRecord) -> Checklist:
    return Checklist.model_validate(record.payload)


async def published_checklist(session: AsyncSession, notice_id: uuid.UUID) -> ChecklistRecord | None:
    published = await published_checklists(session, [notice_id])
    return published.get(notice_id)


async def published_checklists(
    session: AsyncSession, notice_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, ChecklistRecord]:
    """The latest published checklist per notice."""

    if not notice_ids:
        return {}
    records = await session.scalars(
        select(ChecklistRecord)
        .where(ChecklistRecord.notice_id.in_(notice_ids), ChecklistRecord.status == PUBLISHED)
        .order_by(
            ChecklistRecord.published_at.desc().nulls_last(),
            ChecklistRecord.created_at.desc(),
            ChecklistRecord.id,
        )
    )
    latest: dict[uuid.UUID, ChecklistRecord] = {}
    for record in records:
        latest.setdefault(record.notice_id, record)
    return latest
