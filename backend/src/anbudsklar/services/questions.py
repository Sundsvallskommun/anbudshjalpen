"""Questions about a procurement's documents (besvara_fraga)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from anbudsklar.ai.engine import AiEngine, QuestionTurn
from anbudsklar.api.schemas import AnswerView, QuestionRequest, QuestionTurnIn, ReadSummary
from anbudsklar.contracts import Task
from anbudsklar.documents.bundle import PageRef, build_document_set
from anbudsklar.documents.citations import verify_answer
from anbudsklar.documents.store import current_documents, current_version, load_paged_documents
from anbudsklar.models import Company, Document, QuestionLog
from anbudsklar.search.checklists import checklist_payload
from anbudsklar.search.queries import search_document
from anbudsklar.services.access import Viewer
from anbudsklar.services.ai_usage import TokenPrices, record_call, usage_view
from anbudsklar.services.answers import answer_inputs
from anbudsklar.services.checklists import visible_checklist
from anbudsklar.services.contexts import notice_context, unread_filenames
from anbudsklar.services.dates import utcnow
from anbudsklar.services.deadlines import question_deadline, tender_deadline
from anbudsklar.services.errors import ConflictError
from anbudsklar.services.notices import formal_question_url, get_notice
from anbudsklar.services.tools import engine_tools, tool_use

# Earlier turns sent to the engine, newest first, until this many characters. The model
# needs the recent context of the conversation, not every word of it, and an anonymous
# caller must not be able to make each question cost a whole extra document.
MAX_HISTORY_CHARS = 12_000
# Pages our search offers the bundle when the documents do not all fit (decision 0012).
MAX_SEARCH_HITS = 40


async def ask_question(
    session: AsyncSession,
    engine: AiEngine,
    notice_id: uuid.UUID,
    request: QuestionRequest,
    viewer: Viewer,
    *,
    eavrop_url: str,
    prices: TokenPrices | None = None,
) -> AnswerView:
    """Answer from the procurement's documents and the buyer's published answers, and log the question.

    Prefer the current version of the visible checklist's main document, else the first
    current document. Older versions stay addressable for historical citations.
    `build_document_set` decides how much of them the engine reads. Anonymous visitors may
    ask; their log row has no company. Buyers' own test questions are not logged, and
    neither are questions asked after the tender deadline, so that insights only reflect
    suppliers during the tender period.
    """

    notice = await get_notice(session, notice_id)
    checklist = await visible_checklist(session, notice.id, viewer)
    original = await session.get(Document, checklist.document_id) if checklist else None
    latest = await current_version(session, original) if original else None
    current = await current_documents(session, notice.id, main=latest)
    if not current:
        raise ConflictError("Det finns inget underlag att ställa frågor om för den här upphandlingen ännu.")
    main = current[0]
    documents = await load_paged_documents(session, current)
    hits = await search_document(session, notice.id, request.question, limit=MAX_SEARCH_HITS)
    document_set = build_document_set(
        documents,
        hits=[PageRef(str(hit.document_id), hit.page_no) for hit in hits],
        unread_files=unread_filenames(notice),
    )

    answers = await answer_inputs(session, notice.id)
    answer, run = await engine.answer_question(
        notice_context(notice), document_set, request.question, bounded_history(request.history), answers
    )
    await record_call(session, Task.ANSWER_QUESTION, run, notice_id=notice.id)
    verified = verify_answer(answer, documents, answers)

    read = ReadSummary.from_documents(document_set)
    tools = [
        tool_use("sok_underlag", _counted(len(hits), "träff", "träffar")),
        tool_use("las_underlag", f"{read.pages_read} av {read.pages_total} sidor"),
    ]
    if answers:
        tools.append(tool_use("hamta_svar", _counted(len(answers), "svar", "svar")))
    tools += engine_tools(run)

    payload = checklist_payload(checklist) if checklist else None
    deadline = await tender_deadline(session, notice, checklist)
    now = utcnow()
    if not viewer.is_buyer and (deadline is None or deadline > now):
        owner, sample = await _question_sample(session, viewer, request.question, now)
        session.add(
            QuestionLog(
                notice_id=notice.id,
                company_id=owner,
                question=sample,
                found_in_document=verified.found_in_document,
                suggested_formal_question=verified.suggest_formal_question,
            )
        )
        await session.flush()

    return AnswerView(
        answer=verified,
        engine=run.engine,
        usage=usage_view(run, prices),
        tools=tools,
        document_id=main.id,
        read=read,
        question_deadline=question_deadline(notice, payload),
        formal_question_url=formal_question_url(notice, eavrop_url),
    )


def _counted(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def bounded_history(turns: Sequence[QuestionTurnIn]) -> list[QuestionTurn]:
    """The latest turns that fit in MAX_HISTORY_CHARS, in the order they were asked."""

    kept: list[QuestionTurn] = []
    used = 0
    for turn in reversed(turns):
        used += len(turn.question) + len(turn.answer)
        if used > MAX_HISTORY_CHARS:
            break
        kept.append(QuestionTurn(question=turn.question, answer=turn.answer))
    return kept[::-1]


async def _question_sample(
    session: AsyncSession, viewer: Viewer, question: str, now: datetime
) -> tuple[uuid.UUID | None, str | None]:
    """Retain only counters if a previous login or a slow answer can no longer be tied to its owner."""
    if viewer.unresolved_session:
        return None, None
    if viewer.company_id is None:
        return None, question  # genuinely anonymous when the request arrived
    owner = await session.scalar(
        select(Company.id)
        .where(Company.id == viewer.company_id, or_(~Company.is_lab, Company.expires_at > now))
        .with_for_update(read=True, key_share=True)
    )
    return owner, question if owner is not None else None
