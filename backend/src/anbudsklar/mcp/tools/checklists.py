"""The published checklist for a notice, with the provenance of each entry."""

from __future__ import annotations

from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from anbudsklar.contracts import AnswerCitation, Checklist, Citation, PublishedAnswerInput
from anbudsklar.documents.citations import AnswerIndex
from anbudsklar.documents.store import document_versions
from anbudsklar.mcp.context import ToolContext
from anbudsklar.mcp.output import (
    citation_text,
    count,
    fit_lines,
    format_date,
    format_datetime,
    more_hint,
)
from anbudsklar.mcp.tools.common import READ_ONLY, Offset, UpphandlingId, notice_label, require_notice
from anbudsklar.models import ChecklistRecord, Notice
from anbudsklar.search.checklists import published_checklist
from anbudsklar.services.answers import answer_inputs

ChecklistPart = Literal["alla", "datum", "krav", "bilagor", "utvardering", "begrepp"]
Avsnitt = Annotated[
    ChecklistPart,
    Field(
        description=(
            "Vilken del som visas: datum, krav (skallkrav och andra krav), bilagor, utvardering, begrepp "
            "eller alla (standard)."
        )
    ),
]

_REQUIREMENT_KINDS = {
    "skallkrav": "skallkrav",
    "kvalificeringskrav": "kvalificeringskrav",
    "krav_pa_uppdraget": "krav på uppdraget",
    "avtalsvillkor": "avtalsvillkor",
}
_DATE_KINDS = {
    "fragestopp": "Frågestopp",
    "sista_anbudsdag": "Sista anbudsdag",
    "anbudets_giltighet": "Anbudets giltighetstid",
    "tilldelning": "Tilldelning",
    "avtalsstart": "Avtalsstart",
    "annat": "Övrigt datum",
}
_PART_TITLES = {
    "datum": "Viktiga datum",
    "krav": "Krav",
    "bilagor": "Bilagor som ska lämnas",
    "utvardering": "Utvärdering",
    "begrepp": "Begrepp",
    "oklart": "Oklart i underlaget",
}


def register(server: FastMCP, ctx: ToolContext) -> None:
    @server.tool(
        name="hamta_checklista",
        title="Hämta checklista",
        annotations=READ_ONLY,
        structured_output=False,
        description=(
            "Hämta checklistan för en upphandling: skallkrav och andra krav, bilagor som ska lämnas, "
            "utvärdering, viktiga datum och begrepp. En publicerad lista kan vara granskad av inköp eller "
            "automatiskt publicerad. Ange dokument och sida när du återger ett krav, samt inköps publicerade "
            "svar om kravet hänvisar till det. Kontrollera osäkra källor mot aktuella handlingar med "
            "lasa_sidor eller mot hamta_fragor_svar."
        ),
    )
    async def hamta_checklista(
        upphandling_id: UpphandlingId, avsnitt: Avsnitt = "alla", offset: Offset = 0
    ) -> str:
        async with ctx.session() as session:
            notice = await require_notice(session, upphandling_id)
            record = await published_checklist(session, notice.id)
            if record is None:
                return (
                    f"Det finns ingen publicerad checklista för {notice_label(notice)} ännu. "
                    "Svara direkt från underlaget med sok_i_underlag och lasa_sidor.\n"
                )
            checklist = Checklist.model_validate(record.payload)
            versions = await document_versions(session, notice.id)
            documents = {str(document.id): (document.filename, current) for document, current in versions}
            answers = (
                await answer_inputs(session, notice.id)
                if any(requirement.answer_citation for requirement in checklist.requirements)
                else []
            )
            items = _items(
                checklist, documents, str(record.document_id), {answer.key: answer for answer in answers}
            )
            return _render(notice, record, checklist, items, avsnitt, offset, ctx.budget)


def _render(
    notice: Notice,
    record: ChecklistRecord,
    checklist: Checklist,
    entries: list[tuple[str, str]],
    part: ChecklistPart,
    offset: int,
    budget: int,
) -> str:
    items = [item for item in entries if part == "alla" or item[0] == part]
    publication = (
        "Granskad av inköp. Publicerad"
        if record.approved_at is not None
        else "Automatiskt publicerad utan granskning av inköp"
    )
    published_at = format_datetime(record.published_at)
    header = [f"Publicerad checklista för {notice_label(notice)}. {publication} {published_at}."]
    if offset == 0 and part == "alla":
        header.append(f"Sammanfattning: {checklist.summary}")
        if checklist.procedure:
            header.append(f"Förfarande: {checklist.procedure}")
    if not items:
        return "\n".join([*header, "Checklistan har inga punkter i den delen."]) + "\n"
    if offset >= len(items):
        return f"Den delen har bara {count(len(items), 'punkt', 'punkter')}. Anropa igen med offset=0.\n"

    remaining = items[offset:]
    shown = fit_lines([line for _, line in remaining], budget)
    last = offset + shown
    lines = [*header, f"Punkt {offset + 1}–{last} av {len(items)}."]
    current_part = ""
    for item_part, line in remaining[:shown]:
        if item_part != current_part:
            lines += ["", f"## {_PART_TITLES[item_part]}"]
            current_part = item_part
        lines.append(line)
    if last < len(items):
        lines.append(more_hint("offset", last, what="punkter"))
    return "\n".join(lines) + "\n"


def _published_answer(citation: AnswerCitation, answers: dict[str, PublishedAnswerInput]) -> str:
    """Keep the original answer's identity even if the supplier-facing numbering or wording changed."""

    answer = answers.get(citation.answer_key) if citation.answer_key else None
    if answer is not None and citation.check in ("verified", "moved"):
        # Check just this answer. Another answer can legitimately contain the same short quote.
        current = AnswerIndex([answer]).verify(citation.model_copy(update={"answer": 1}))
        if current.check == "verified":
            return f'Inköps publicerade svar {answer.number} i e-Avrop (kontrollerat): "{citation.quote}"'
    return f'Hänvisningen till inköps publicerade svar kunde inte bekräftas: "{citation.quote}"'


def _items(
    checklist: Checklist,
    documents: dict[str, tuple[str, bool]],
    main_document_id: str,
    answers: dict[str, PublishedAnswerInput],
) -> list[tuple[str, str]]:
    """Every checklist entry as (part, line), in reading order."""

    def document_source(citation: Citation) -> str:
        # Before multi-document checklists, references without a document named the stored main file.
        document_id = citation.document_id
        if document_id is None and not citation.document:
            document_id = main_document_id
        if document_id is None or document_id not in documents:
            return f'Dokumentet kunde inte bekräftas för citatet på s. {citation.page}: "{citation.quote}"'
        filename, current = documents[document_id]
        version = "" if current else ", äldre dokumentversion"
        return f"{filename} (dokument_id {document_id}{version}), {citation_text(citation)}"

    items: list[tuple[str, str]] = []
    for key_date in checklist.dates:
        when = format_date(key_date.date)
        items.append(
            (
                "datum",
                f"- {_DATE_KINDS[key_date.kind]}: {when}. {key_date.description} "
                f"Källa: {document_source(key_date.citation)}",
            )
        )
    for requirement in checklist.requirements:
        evidence = f" Bevis: {requirement.evidence}." if requirement.evidence else ""
        answer = (
            f" {_published_answer(requirement.answer_citation, answers)}"
            if requirement.answer_citation
            else ""
        )
        items.append(
            (
                "krav",
                f"- {requirement.id} ({_REQUIREMENT_KINDS[requirement.kind]}) {requirement.title}: "
                f"{requirement.plain_language}{evidence} "
                f"Källa: {document_source(requirement.citation)}{answer}",
            )
        )
    for attachment in checklist.attachments:
        description = f": {attachment.description}" if attachment.description else ""
        items.append(
            ("bilagor", f"- {attachment.name}{description}. Källa: {document_source(attachment.citation)}")
        )
    for criterion in checklist.evaluation:
        weight = f" ({criterion.weight_percent:g} %)" if criterion.weight_percent is not None else ""
        items.append(
            (
                "utvardering",
                f"- {criterion.name}{weight}: {criterion.how_assessed} "
                f"Källa: {document_source(criterion.citation)}",
            )
        )
    for term in checklist.terms:
        source = f" Källa: {document_source(term.citation)}" if term.citation else ""
        items.append(("begrepp", f"- {term.term}: {term.explanation}{source}"))
    items += [("oklart", f"- {question}") for question in checklist.open_questions]
    return items
