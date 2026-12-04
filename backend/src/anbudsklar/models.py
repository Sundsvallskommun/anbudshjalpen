"""Database models (SQLAlchemy 2.0, PostgreSQL).

Search uses PostgreSQL itself: generated `tsvector` columns with the Swedish text
search configuration, plus `pg_trgm` for fuzzy matching (see decision 0005). Company
data is kept to a minimum and every company-owned row carries `company_id` so that
queries can be scoped per company.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any, ClassVar

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map: ClassVar[dict[Any, Any]] = {dict[str, Any]: JSONB, list[str]: ARRAY(Text)}


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _changed_at() -> Mapped[datetime]:
    """When a row last changed, set by the application clock.

    Freshness checks (e.g. matching) compare these with other application-set times.
    The database clock (`now()` is the transaction start, and Postgres may run on another
    clock) would make such comparisons depend on timing, so it is only the fallback for
    rows inserted outside the ORM.
    """

    return mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, server_default=func.now()
    )


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# --- Procurement data ---------------------------------------------------------------


class Notice(Base):
    """A procurement notice from TED, e-Avrop, the fixtures or manual entry."""

    __tablename__ = "notices"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_notices_source_external_id"),
        Index("ix_notices_search", "search", postgresql_using="gin"),
        Index("ix_notices_cpv_codes", "cpv_codes", postgresql_using="gin"),
        Index(
            "ix_notices_title_trgm",
            "title",
            postgresql_using="gin",
            postgresql_ops={"title": "gin_trgm_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    source: Mapped[str] = mapped_column(String(32))  # ted | eavrop | fixture | manual
    external_id: Mapped[str] = mapped_column(String(128))
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    buyer: Mapped[str | None] = mapped_column(Text)
    # The reference people quote for the procurement: the buyer's own identifier in TED
    # (eForms BT-22), e-Avrop's id, or the fixture's diarienummer ("DEMO-2026-0147").
    reference_number: Mapped[str | None] = mapped_column(Text)
    cpv_codes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    notice_type: Mapped[str | None] = mapped_column(String(64))  # contract | award | planned | ...
    procedure: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="open")  # open | closed | awarded | planned
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # What `deadline_at` is the last day for: "tender" (sista anbudsdag) or "request" (sista
    # dag för anbudsansökan), when a restricted procedure's notice only gives that one.
    deadline_kind: Mapped[str] = mapped_column(String(16), default="tender", server_default="tender")
    estimated_value_sek: Mapped[int | None] = mapped_column(BigInteger)
    place: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    documents_url: Mapped[str | None] = mapped_column(Text)
    # The last day for questions to the buyer as the source states it (e-Avrop's time table),
    # stored as the end of that day. None when the source gives none; the published checklist's
    # frågestopp then stands in (`services.notices`). A source's date goes before a model's.
    question_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Files the source lists for the notice that were not read in, as [{"filename", "reason"}]:
    # a format the extraction does not read, a file too large or unreadable. Shown to people and
    # to the engines, so nobody takes the documents here for the whole set.
    unread_files: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")
    is_fictitious: Mapped[bool] = mapped_column(Boolean, default=False)
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    search: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('swedish', coalesce(title, '')), 'A') || "
            "setweight(to_tsvector('swedish', coalesce(description, '')), 'B') || "
            "setweight(to_tsvector('swedish', coalesce(buyer, '')), 'C')",
            persisted=True,
        ),
    )
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _changed_at()

    documents: Mapped[list[Document]] = relationship(back_populates="notice")
    checklists: Mapped[list[ChecklistRecord]] = relationship(back_populates="notice")


class Document(Base):
    """A procurement document (förfrågningsunderlag) attached to a notice.

    The `interpret_*` columns hold the state of failed interpretations, so that the
    worker backs off instead of resending a failing document every run: no failures
    (attempts 0), waiting for a retry (`interpret_retry_at` set), or given up (attempts
    above 0 and no retry time) until a buyer asks for a new interpretation.
    """

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint(
            "notice_id",
            "source_filename",
            "sha256",
            name="uq_documents_source_content",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(Text)
    mimetype: Mapped[str] = mapped_column(String(128))
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    storage_path: Mapped[str] = mapped_column(Text)
    is_fictitious: Mapped[bool] = mapped_column(Boolean, default=False)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    # False for an attachment that the worker should not interpret on its own: e-Avrop gives a
    # notice many files, and only its main document becomes a checklist without a buyer asking.
    auto_interpret: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    interpret_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    interpret_error: Mapped[str | None] = mapped_column(Text)
    interpret_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # e-Avrop owns these file names. Uploads keep their existing content-level deduplication.
    source_filename: Mapped[str | None] = mapped_column(Text)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when the source published a newer file under the same name: the row and its pages stay,
    # so source links into old checklists keep working, but only current documents reach the
    # engines, the search, MCP and the document list.
    superseded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"))
    # The text extraction that made the pages (`documents.extract.EXTRACTION_VERSION`), so that an
    # improved extraction reaches stored documents (job `reextract_outdated`).
    extraction_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # Pages without readable text (scans, images), counted at extraction and shown to inköp.
    empty_pages: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # How the file was produced when that matters for reading it: "eavrop" for an export from
    # e-Avrop's forms (`documents.eavrop_export`), else None.
    layout: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = _created_at()

    notice: Mapped[Notice] = relationship(back_populates="documents")
    pages: Mapped[list[DocumentPage]] = relationship(
        back_populates="document", order_by="DocumentPage.page_no", cascade="all, delete-orphan"
    )


class DocumentPage(Base):
    """Extracted text for one page, indexed for full-text and fuzzy search."""

    __tablename__ = "document_pages"
    __table_args__ = (
        Index("ix_document_pages_search", "search", postgresql_using="gin"),
        Index(
            "ix_document_pages_text_trgm",
            "text",
            postgresql_using="gin",
            postgresql_ops={"text": "gin_trgm_ops"},
        ),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    page_no: Mapped[int] = mapped_column(Integer, primary_key=True)  # 1-based
    text: Mapped[str] = mapped_column(Text, default="")
    section: Mapped[str | None] = mapped_column(String(64))  # e.g. kvalificering, utvardering
    search: Mapped[Any] = mapped_column(
        TSVECTOR, Computed("to_tsvector('swedish', coalesce(text, ''))", persisted=True)
    )

    document: Mapped[Document] = relationship(back_populates="pages")


class PublishedAnswer(Base):
    """A question a supplier asked the buyer about a notice, with the answer the buyer published.

    These are the questions and answers e-Avrop shows on the notice's public page, read from
    the announcement's question log (decision 0013). Only answered questions are stored, and
    never who asked: the log we read carries no names, and the buyer's answer reaches every
    supplier anyway. `external_key` identifies the question in its source, so that a re-read
    updates an edited answer and removes a withdrawn one instead of storing it twice.
    """

    __tablename__ = "published_answers"
    __table_args__ = (UniqueConstraint("notice_id", "external_key", name="uq_published_answers_notice_key"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))  # eavrop
    external_key: Mapped[str] = mapped_column(String(64))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    asked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _changed_at()


class ChecklistRecord(Base):
    """An AI-produced checklist for a notice and its approval state.

    Status moves draft -> approved -> published (or rejected). Only published
    checklists are shown to companies and exposed over MCP. This mirrors the human
    review checkpoint of an Eneo Flow.
    """

    __tablename__ = "checklists"

    id: Mapped[uuid.UUID] = _uuid_pk()
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id", ondelete="CASCADE"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    __mapper_args__: Mapping[str, object] = {"version_id_col": revision}

    status: Mapped[str] = mapped_column(String(16), default="draft")
    engine: Mapped[str] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(Text)
    contract_version: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)  # contracts.Checklist
    verification: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # summary counts
    # The published answers the checklist was interpreted with (decision 0018); empty when there were none.
    answers_digest: Mapped[str | None] = mapped_column(String(64))
    # The documents it was interpreted from, ids and extraction versions (decision 0020). None on
    # checklists made before the decision, which read one document.
    documents_digest: Mapped[str | None] = mapped_column(String(64))
    # When inköp last saved the checklist; a saved draft is never replaced by a new interpretation.
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer_note: Mapped[str | None] = mapped_column(Text)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()

    notice: Mapped[Notice] = relationship(back_populates="checklists")


class Agreement(Base):
    """An entry in the procurement department's agreement catalogue (avtalskatalog)."""

    __tablename__ = "agreements"

    id: Mapped[uuid.UUID] = _uuid_pk()
    external_id: Mapped[str] = mapped_column(String(128), unique=True)
    title: Mapped[str] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    cpv_codes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    supplier: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    extension_months: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    max_end_date: Mapped[date | None] = mapped_column(Date)
    previous_requirements: Mapped[str | None] = mapped_column(Text)
    is_fictitious: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created_at()


class LouSection(Base):
    """One section (paragraf) of LOU (SFS 2016:1145), from Riksdagen's open data."""

    __tablename__ = "lou_sections"
    __table_args__ = (
        UniqueConstraint("chapter", "section", name="uq_lou_sections_chapter_section"),
        Index("ix_lou_sections_search", "search", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chapter: Mapped[str] = mapped_column(String(8))  # "4", "19 a" (LOU has lettered chapters)
    chapter_title: Mapped[str | None] = mapped_column(Text)
    section: Mapped[str] = mapped_column(String(16))  # "1", "2 a"
    heading: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    sort_key: Mapped[int] = mapped_column(Integer, default=0)
    consolidated_through: Mapped[str | None] = mapped_column(String(32))  # e.g. "SFS 2026:880"
    search: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('swedish', "
            "coalesce(heading, '') || ' ' || coalesce(chapter_title, '')), 'A') || "
            "setweight(to_tsvector('swedish', coalesce(text, '')), 'B')",
            persisted=True,
        ),
    )


class PolicyDocument(Base):
    """One of the municipality's steering documents for purchasing (styrdokument), from data/styrdokument/.

    Decision 0022: a source class of its own next to LOU. A steering document binds the
    municipality's own purchasers, not the supplier, so everything that shows one labels
    it "Kommunens styrdokument", never as law.
    """

    __tablename__ = "policy_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True)  # the file name without .md
    title: Mapped[str] = mapped_column(Text)
    short_title: Mapped[str] = mapped_column(String(64))  # "Inköpsstrategin": the reference prefix
    decided_by: Mapped[str | None] = mapped_column(Text)
    decided_on: Mapped[date | None] = mapped_column(Date)
    diarienummer: Mapped[str | None] = mapped_column(String(64))
    validity: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)  # the public PDF; sections link to it with #page=N
    retrieved_on: Mapped[date | None] = mapped_column(Date)


class PolicySection(Base):
    """One numbered section ("5.2 Hållbara inköp") of a steering document, with its PDF pages."""

    __tablename__ = "policy_sections"
    __table_args__ = (
        UniqueConstraint("document_id", "number", name="uq_policy_sections_document_number"),
        Index("ix_policy_sections_search", "search", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("policy_documents.id", ondelete="CASCADE"))
    number: Mapped[str] = mapped_column(String(16))  # "5.2"
    heading: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    page_start: Mapped[int] = mapped_column(Integer)
    page_end: Mapped[int] = mapped_column(Integer)
    sort_key: Mapped[int] = mapped_column(Integer, default=0)
    search: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('swedish', coalesce(heading, '')), 'A') || "
            "setweight(to_tsvector('swedish', coalesce(text, '')), 'B')",
            persisted=True,
        ),
    )
    # Loaded with the section: references and links need the document, and the async
    # session cannot load it lazily.
    document: Mapped[PolicyDocument] = relationship(lazy="joined")


class CpvCode(Base):
    """The EU Common Procurement Vocabulary (CPV 2008) with Swedish labels."""

    __tablename__ = "cpv_codes"
    __table_args__ = (
        Index(
            "ix_cpv_codes_label_trgm",
            "label_sv",
            postgresql_using="gin",
            postgresql_ops={"label_sv": "gin_trgm_ops"},
        ),
        Index("ix_cpv_codes_search", "search", postgresql_using="gin"),
    )

    code: Mapped[str] = mapped_column(String(8), primary_key=True)  # without check digit
    label_sv: Mapped[str] = mapped_column(Text)
    parent_code: Mapped[str | None] = mapped_column(String(8))
    level: Mapped[int] = mapped_column(Integer)
    search: Mapped[Any] = mapped_column(
        TSVECTOR, Computed("to_tsvector('swedish', coalesce(label_sv, ''))", persisted=True)
    )


# --- Companies, users and their data ------------------------------------------------


class Company(Base):
    """A fictitious company or a workshop participant's limited profile (decision 0010)."""

    __tablename__ = "companies"
    __table_args__ = (
        CheckConstraint(
            "NOT is_lab OR (org_number IS NULL AND cardinality(municipalities) = 0 AND employees IS NULL "
            "AND annual_turnover_sek IS NULL AND cardinality(certifications) = 0 AND insurance IS NULL "
            "AND public_references IS NULL)",
            name="ck_lab_profile_fields",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    org_number: Mapped[str | None] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, default="")
    cpv_codes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    municipalities: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    employees: Mapped[int | None] = mapped_column(Integer)
    annual_turnover_sek: Mapped[int | None] = mapped_column(BigInteger)
    certifications: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    insurance: Mapped[str | None] = mapped_column(Text)
    public_references: Mapped[str | None] = mapped_column(Text)
    is_fictitious: Mapped[bool] = mapped_column(Boolean, default=True)
    # A lab company (decision 0010): created by a workshop participant behind the access code,
    # listed on the login page by name, and deleted once `expires_at` has passed.
    is_lab: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _changed_at()


class User(Base):
    """A demo user. PoC-only: login is a persona picker, not real authentication."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, unique=True)
    role: Mapped[str] = mapped_column(String(16))  # foretagare | inkopare
    company_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("companies.id"))
    created_at: Mapped[datetime] = _created_at()


class MatchRecord(Base):
    """A fit assessment of one notice for one company (contracts.MatchAssessment).

    A record whose notice no longer passes the prefilter is marked `stale` rather than
    deleted, so that `dismissed` and `notified_at` survive when it passes again.
    """

    __tablename__ = "match_assessments"
    __table_args__ = (UniqueConstraint("company_id", "notice_id", name="uq_match_company_notice"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id", ondelete="CASCADE"))
    fit: Mapped[str] = mapped_column(String(16))
    prefilter_score: Mapped[float | None] = mapped_column()
    engine: Mapped[str] = mapped_column(String(32))
    # The rules and prompt version it was made under (services.matching.ASSESSMENT_VERSION);
    # one made under another version is made again, so stored texts follow the current wording.
    assessment_version: Mapped[str | None] = mapped_column(String(32))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    dismissed: Mapped[bool] = mapped_column(Boolean, default=False)
    stale: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # every user has been told
    created_at: Mapped[datetime] = mapped_column(  # when assessed; compared with _changed_at() values
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class MatchNotification(Base):
    """One "Ny träff" e-mail to one user about one notice.

    The unique constraint reserves the recipient during delivery. The worker commits
    the row only after SMTP accepts the message.
    """

    __tablename__ = "match_notifications"
    __table_args__ = (UniqueConstraint("user_id", "notice_id", name="uq_match_notifications_user_notice"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id", ondelete="CASCADE"))
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class QuestionLog(Base):
    """A question asked about a notice, kept for aggregated insights only.

    Insights never expose `company_id`, and are shown to buyers only after the
    tender deadline (see docs/architecture.md, Dataskydd).
    """

    __tablename__ = "question_logs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id", ondelete="CASCADE"))
    company_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"))
    question: Mapped[str | None] = mapped_column(Text)  # NULL after the lab participant’s text is purged
    found_in_document: Mapped[bool | None] = mapped_column(Boolean)
    suggested_formal_question: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created_at()


class Reminder(Base):
    """An e-mail reminder for a deadline, sent by the worker."""

    __tablename__ = "reminders"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))  # fragestopp | sista_anbudsdag | anbudsansokan | egen
    note: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()


class AppSetting(Base):
    """A setting inköp changes at run time (decision 0011): one row per key, JSON-valued."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class AiCall(Base):
    """One completed call to the AI engine, for the usage and cost statistics on Drift.

    Only calls that returned a result are recorded, in the caller's transaction, so a
    result that is then thrown away is not counted. The token counts are the provider's
    own where the engine passes them on (`openai`), and None where it does not: the
    heuristic engine has no model, and the Eneo adapter does not read Eneo's counts yet
    (`anbudsklar.ai.eneo`). Nothing about the content is kept: not the question, the
    document, the draft or the answer. `notice_id` says which procurement the call
    served, when one did.
    """

    __tablename__ = "ai_calls"
    __table_args__ = (Index("ix_ai_calls_created_at", "created_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    task: Mapped[str] = mapped_column(String(32))  # contracts.Task
    engine: Mapped[str] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    notice_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("notices.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(  # application clock, as the statistics window is
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class JobRun(Base):
    """Bookkeeping for scheduled and manual jobs (ingestion, extraction, matching)."""

    __tablename__ = "job_runs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    job: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="running")  # running | ok | failed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stats: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
