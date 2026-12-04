"""Resolve notice and checklist deadlines and keep derived reminders in step with them."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from anbudsklar.contracts import Checklist, deadline_kind
from anbudsklar.documents.values import states_tender_deadline
from anbudsklar.models import ChecklistRecord, Notice, Reminder
from anbudsklar.search.checklists import (
    PUBLISHED,
    checklist_payload,
    current_citation_pages,
    published_checklist,
    published_checklists,
)
from anbudsklar.services.dates import end_of_local_day, local_date, local_datetime

REMINDER_LEAD = timedelta(days=2)
REMINDER_TIME = time(8, 0)
DERIVED_KINDS = ("fragestopp", "sista_anbudsdag", "anbudsansokan")


def key_date(checklist: Checklist, kind: str) -> date | None:
    """First dated entry of a kind (fragestopp, sista_anbudsdag, ...)."""

    return next((item.date for item in checklist.dates if item.kind == kind and item.date), None)


async def tender_deadline(
    session: AsyncSession, notice: Notice, record: ChecklistRecord | None
) -> datetime | None:
    """When the tender period ends, or None while nobody knows.

    Usually the notice's deadline. A restricted procedure's notice only gives the last day
    for anbudsansökan; its tender deadline comes later, so only a checklist that names
    sista anbudsdag tells it, as the end of that day.
    """

    if deadline_kind(notice.deadline_kind) == "tender":
        return notice.deadline_at
    if record is None or record.status != PUBLISHED:
        return None
    day: date | None = None
    sources: list[tuple[tuple[uuid.UUID, int], str]] = []
    for item in checklist_payload(record).dates:
        if item.kind != "sista_anbudsdag":
            continue
        citation = item.citation
        if (
            item.date is None
            or (day is not None and item.date != day)
            or citation.check not in {"verified", "moved"}
        ):
            return None
        day = item.date
        try:
            doc_id = uuid.UUID(citation.document_id) if citation.document_id else record.document_id
        except ValueError:
            return None
        sources.append(((doc_id, citation.found_page or citation.page), citation.quote))
    if day is None:
        return None
    pages = await current_citation_pages(session, notice.id, [ref for ref, _ in sources])
    if any(not states_tender_deadline(quote, day, pages.get(ref, "")) for ref, quote in sources):
        return None
    deadline = end_of_local_day(day)
    return deadline if notice.deadline_at is None or deadline >= notice.deadline_at else None


def question_deadline(notice: Notice, checklist: Checklist | None) -> datetime | None:
    """Frågestopp as a moment: the source's own date first, else the published checklist's.

    e-Avrop states the last day for questions in its time table; a checklist's date is what
    a model read in the document, verified or not. Lists, Fråga AI and reminders all use
    this, so they never disagree about it.
    """

    if notice.question_deadline_at is not None:
        return notice.question_deadline_at
    day = key_date(checklist, "fragestopp") if checklist else None
    return end_of_local_day(day) if day else None


def planned_due_at(deadline: date) -> datetime:
    """Two days before the deadline at 08:00 Stockholm time."""

    return local_datetime(deadline - REMINDER_LEAD, REMINDER_TIME)


def derived_due_at(deadline: date, now: datetime) -> datetime:
    """Two days before the deadline at 08:00 Stockholm time, or now if that moment has passed."""

    return max(planned_due_at(deadline), now)


def reminder_deadline(notice: Notice, kind: str, checklist: Checklist | None) -> datetime | None:
    """The deadline a reminder of this kind follows, as a moment; None for "egen" and unknown ones.

    The source provides the last day for questions and requests to participate. For a
    tender reminder, a published checklist can give a more specific date; the notice
    supplies the time when both give the same day. A date without a time lasts until
    the end of that day in Stockholm.

    When the notice's deadline is the last day for anbudsansökan, only an "anbudsansokan"
    reminder follows it, and sista anbudsdag is known from the checklist alone.
    """

    if kind not in DERIVED_KINDS:
        return None
    own_kind = "sista_anbudsdag" if deadline_kind(notice.deadline_kind) == "tender" else "anbudsansokan"
    own = notice.deadline_at if kind == own_kind else None
    if kind == "anbudsansokan":
        return own  # no checklist names it
    if kind == "fragestopp":
        return question_deadline(notice, checklist)
    day = key_date(checklist, kind) if checklist else None
    if day is None:
        return own
    if own is not None and local_date(own) == day:
        return own
    return end_of_local_day(day)


async def deadline_at_for(session: AsyncSession, notice: Notice, kind: str) -> datetime | None:
    if kind not in DERIVED_KINDS:
        return None
    record = await published_checklist(session, notice.id)
    return reminder_deadline(notice, kind, checklist_payload(record) if record else None)


async def reschedule_for_notices(
    session: AsyncSession, notice_ids: Sequence[uuid.UUID], now: datetime
) -> None:
    """Update pending derived reminders in the transaction that changes the published deadlines."""

    if not notice_ids:
        return
    rows = (
        await session.execute(
            select(Reminder, Notice)
            .join(Notice, Notice.id == Reminder.notice_id)
            .where(
                Reminder.notice_id.in_(notice_ids),
                Reminder.sent_at.is_(None),
                Reminder.kind.in_(DERIVED_KINDS),
            )
            .order_by(Reminder.id)
            .with_for_update(of=Reminder)
        )
    ).all()
    if not rows:
        return
    records = await published_checklists(session, sorted({notice.id for _, notice in rows}))
    checklists = {notice_id: checklist_payload(record) for notice_id, record in records.items()}
    for reminder, notice in rows:
        deadline = reminder_deadline(notice, reminder.kind, checklists.get(notice.id))
        if deadline is None:
            continue
        planned = planned_due_at(local_date(deadline))
        if planned > now or reminder.due_at > now:
            reminder.due_at = max(planned, now)
    await session.flush()


async def reconcile_pending_reminders(session: AsyncSession, now: datetime) -> None:
    """On worker startup, catch up rows written before imports followed deadline changes."""

    last_id: uuid.UUID | None = None
    while True:
        query = select(Reminder.notice_id).where(Reminder.sent_at.is_(None), Reminder.kind.in_(DERIVED_KINDS))
        if last_id is not None:
            query = query.where(Reminder.notice_id > last_id)
        notice_ids = (await session.scalars(query.distinct().order_by(Reminder.notice_id).limit(100))).all()
        if not notice_ids:
            return
        await reschedule_for_notices(session, notice_ids, now)
        await session.commit()
        last_id = notice_ids[-1]
