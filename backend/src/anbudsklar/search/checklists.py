"""The public checklist version used by API, reminders and MCP."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from anbudsklar.contracts import Checklist
from anbudsklar.documents.store import is_current
from anbudsklar.models import ChecklistRecord, Document, DocumentPage

PUBLISHED = "published"


def checklist_payload(record: ChecklistRecord) -> Checklist:
    return Checklist.model_validate(record.payload)


async def current_citation_pages(
    session: AsyncSession, notice_id: uuid.UUID, references: Sequence[tuple[uuid.UUID, int]]
) -> dict[tuple[uuid.UUID, int], str]:
    """The cited pages that still belong to the notice's current procurement documents."""

    rows = await session.execute(
        select(DocumentPage.document_id, DocumentPage.page_no, DocumentPage.text)
        .join(Document, Document.id == DocumentPage.document_id)
        .where(
            Document.notice_id == notice_id,
            is_current(),
            tuple_(DocumentPage.document_id, DocumentPage.page_no).in_(references),
        )
    )
    return {(document_id, page): text for document_id, page, text in rows}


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
