import { Blockquote } from "@astryxdesign/core/Blockquote";
import { Button } from "@astryxdesign/core/Button";
import { Heading } from "@astryxdesign/core/Heading";
import { HStack } from "@astryxdesign/core/HStack";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useNavigate, useSearchParams } from "react-router";
import { useNotice, useSession } from "../api/queries";
import type { AnswerCitation, AnswerView, Citation, ProfileChatView, PublishedAnswerView, RulesView } from "../api/types";
import { ErrorNotice, Loading } from "../components/states";
import { useAskAi } from "../components/ask/AskAiProvider";
import { isAnswered, parsePlaceKey, placeKey, subjectOf, type AskPlace, type Turn } from "../components/ask/askAiState";
import { formalQuestionSentence } from "../components/FormalQuestionAdvice";
import { fittingLine } from "../components/ask/ProfileChatCard";
import { answerMeta, findPublishedAnswer } from "../components/ui/PublishedAnswerQuote";
import { sourceDocuments, type SourceDocument } from "../components/ui/source/sourceTarget";
import { toolLabel } from "../components/ui/ToolsUsed";
import { formatDateTime } from "../lib/format";
import { citationPage, engineLabel } from "../lib/labels";
import { usePageTitle } from "../shell/Page";
import styles from "./AskAiExportPage.module.css";
import { answerParts } from "./notice/steps/question/answerText";
import { readLine } from "./notice/steps/question/AnswerCard";
import { parseRulesAnswer, sourceTitle } from "./rules/rulesAnswer";

const RULES_SUBJECT = "Reglerna för offentlig upphandling";

/** "Verktyg: Sök i LOU · Hämta paragraf i LOU", for the printed answer; nothing when no tool ran. */
export function toolsLine(view: { tools?: ProfileChatView["tools"] }): string | null {
  const tools = view.tools ?? [];
  return tools.length > 0 ? `Verktyg: ${tools.map(toolLabel).join(" · ")}` : null;
}

/** "s. 5", "s. 6 (AI angav 5)" or "s. 5, hittades inte i underlaget", with the file when there are several. */
export function citationLine(citation: Citation, documents: readonly SourceDocument[] = [], mainDocumentId?: string | null): string {
  const page = citationPage(citation);
  let where = `s. ${page}`;
  if (citation.check === "moved") where = `s. ${page} (AI angav ${citation.page})`;
  if (citation.check === "unverified") where = `s. ${citation.page}, hittades inte i underlaget`;
  const id = citation.document_id ?? mainDocumentId;
  const document = documents.find((candidate) => candidate.id === id);
  if (id && !document) return `${where} · dokument-id ${id}`;
  if (document?.historical) return `${where} · ${document.filename} (äldre dokumentversion)`;
  return document && documents.length > 1 ? `${where} · ${document.filename}` : where;
}

/** "fråga 3 · besvarad 9 okt" for a quote of inköp's answer, or that it was not found among the answers (decision 0018). */
export function answerCitationLine(citation: AnswerCitation, answers: readonly PublishedAnswerView[]): string {
  const found = findPublishedAnswer(answers, citation.answer_key);
  if (citation.check === "unverified" || !found) return "hittades inte bland inköps svar";
  return `inköps svar i e-Avrop, ${answerMeta(found.number, found.entry).toLocaleLowerCase("sv")}`;
}

function Paragraphs({ text }: { text: string }) {
  return (
    <>
      {text
        .split(/\n\s*\n/u)
        .map((paragraph) => paragraph.trim())
        .filter(Boolean)
        .map((paragraph, index) => (
          <Text as="p" key={index}>
            {paragraph}
          </Text>
        ))}
    </>
  );
}

function NoticeAnswer({
  view,
  documents,
  answers,
}: {
  view: AnswerView;
  documents: readonly SourceDocument[];
  answers: readonly PublishedAnswerView[];
}) {
  const parts = answerParts(view.answer);
  const answerCitations = view.answer.answer_citations ?? [];
  const needsFormalQuestion = view.answer.suggest_formal_question || !view.answer.found_in_document;
  return (
    <VStack gap={2}>
      {parts.lead && (
        <Text as="p" weight="semibold">
          {parts.lead}
        </Text>
      )}
      {parts.paragraphs.map((paragraph, index) => (
        <Text as="p" key={index}>
          {paragraph}
        </Text>
      ))}
      {answerCitations.length > 0 && (
        <VStack gap={2}>
          <Text type="supporting">Inköp har svarat i e-Avrop:</Text>
          <VStack as="ul" role="list" gap={2}>
            {answerCitations.map((citation, index) => (
              <li key={index}>
                <Blockquote>{`”${citation.quote}” (${answerCitationLine(citation, answers)})`}</Blockquote>
              </li>
            ))}
          </VStack>
        </VStack>
      )}
      {view.answer.citations.length > 0 && (
        <VStack gap={2}>
          <Text type="supporting">Det här står i underlaget:</Text>
          <VStack as="ul" role="list" gap={2}>
            {view.answer.citations.map((citation, index) => (
              <li key={index}>
                <Blockquote>{`”${citation.quote}” (${citationLine(citation, documents, view.document_id)})`}</Blockquote>
              </li>
            ))}
          </VStack>
        </VStack>
      )}
      <Text type="supporting">{readLine(view.read)}</Text>
      {needsFormalQuestion && <Text type="supporting">{formalQuestionSentence(view.question_deadline)}</Text>}
    </VStack>
  );
}

function RulesAnswer({ view }: { view: RulesView }) {
  const parts = parseRulesAnswer(view.answer);
  return (
    <VStack gap={2}>
      {parts.lead && (
        <Text as="p" weight="semibold">
          {parts.lead}
        </Text>
      )}
      {parts.body && <Paragraphs text={parts.body} />}
      {view.answer.sources.length > 0 && (
        <VStack gap={2}>
          <Text type="supporting">{parts.sourcesIntro ?? "Svaret bygger på"}</Text>
          <VStack as="ul" role="list" gap={2}>
            {view.answer.sources.map((source, index) => (
              <li key={index}>
                <Text weight="semibold">{sourceTitle(source)}</Text>
                {source.note && <Text type="supporting">{source.note}</Text>}
                {source.excerpt && <Text>{source.excerpt}</Text>}
                {source.url && <Text type="supporting">{source.url}</Text>}
              </li>
            ))}
          </VStack>
        </VStack>
      )}
    </VStack>
  );
}

function ProfileAnswer({ view }: { view: ProfileChatView }) {
  return (
    <VStack gap={2}>
      <Text as="p" weight="semibold">
        {view.reply}
      </Text>
      {view.applied && (
        <VStack gap={2}>
          <Text type="supporting">Det här ändrades i profilen:</Text>
          <VStack as="ul" role="list" gap={2}>
            {view.changes.map((item) => (
              <li key={item.field}>
                <Text weight="semibold">{item.label}</Text>
                <Text>{item.after ?? "–"}</Text>
                <Text type="supporting">{`Förut: ${item.before ?? "–"}`}</Text>
              </li>
            ))}
          </VStack>
          {fittingLine(view.fitting_notices) && <Text type="supporting">{fittingLine(view.fitting_notices)}</Text>}
        </VStack>
      )}
    </VStack>
  );
}

function PrintedTurn({
  turn,
  number,
  documents,
  answers,
}: {
  turn: Turn;
  number: number;
  documents: readonly SourceDocument[];
  answers: readonly PublishedAnswerView[];
}) {
  const view = turn.answer ?? turn.rules ?? turn.profile;
  const engine = view?.engine ?? "";
  const tools = view ? toolsLine(view) : null;
  return (
    <VStack as="li" gap={3} className={styles.turn}>
      <Heading level={2}>{turn.profile ? `Meddelande ${number}` : `Fråga ${number}`}</Heading>
      <Text weight="semibold">{turn.question}</Text>
      <Text type="supporting">{`Svar, ${engineLabel(engine)}, inte granskat av inköp`}</Text>
      {turn.answer && <NoticeAnswer view={turn.answer} documents={documents} answers={answers} />}
      {turn.rules && <RulesAnswer view={turn.rules} />}
      {turn.profile && <ProfileAnswer view={turn.profile} />}
      {tools && <Text type="supporting">{tools}</Text>}
    </VStack>
  );
}

/** The conversation's heading: the notice on its page, else the general conversation. */
function headingOf(place: AskPlace | null, title: string | undefined): string {
  if (!place) return "Inget samtal";
  return place.kind === "notice" ? (title ?? "Upphandlingen") : RULES_SUBJECT;
}

/** What counts in the end, for the subjects that answered in this conversation. */
function appliesOf(turns: readonly Turn[]): string {
  const subjects = new Set(turns.map(subjectOf));
  const parts: string[] = [];
  if (subjects.has("underlag")) parts.push("Det är alltid förfrågningsunderlaget som gäller.");
  if (subjects.has("regler") || subjects.size === 0) parts.push("Det är alltid lagtexten som gäller.");
  if (subjects.has("profil")) {
    parts.push(turns.some((turn) => turn.profile?.applied)
      ? "Ändringarna är sparade i profilen och går att ändra på profilsidan."
      : "Uppgifterna kommer från er företagsprofil.");
  }
  return parts.join(" ");
}

/**
 * The conversation as a document (decision 0014), outside the frame: the browser prints it or saves it as PDF. The
 * subject, when it was made and that the answers are automatic and not reviewed; then each question with its answer,
 * the quotes with their pages (or the paragraphs of the law) and the line about the formal question. The conversation
 * comes from this tab's panel (`?amne=` names it), so nothing is sent anywhere.
 */
export default function AskAiExportPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const ai = useAskAi();
  const session = useSession();
  const place = parsePlaceKey(params.get("amne"));
  const turns = (place ? (ai.conversations[placeKey(place)] ?? []) : []).filter(isAnswered);
  const notice = useNotice(place?.kind === "notice" ? place.noticeId : "");
  const documents = notice.data ? sourceDocuments(notice.data) : [];
  usePageTitle("Frågor och svar");
  if (session.isPending) return <Loading label="Hämtar samtalet …" />;
  if (session.isError) return <ErrorNotice title="Samtalet kunde inte hämtas" error={session.error} />;
  const subject = headingOf(place, notice.data?.title);
  const applies = appliesOf(turns);
  return (
    <VStack gap={6} padding={6} hAlign="center">
      <HStack gap={2} hAlign="between" vAlign="center" wrap="wrap" className={`${styles.paper} ${styles.toolbar}`}>
        <Button label="Tillbaka" variant="secondary" onClick={() => navigate(-1)} />
        <Button label="Skriv ut eller spara som PDF" variant="primary" onClick={() => window.print()} />
      </HStack>
      <VStack as="article" gap={6} className={styles.paper}>
        <VStack gap={2}>
          <Heading level={1}>Frågor och svar</Heading>
          <Text weight="semibold">{subject}</Text>
          <Text type="supporting">
            {`Från Anbudshjälpen ${formatDateTime(new Date().toISOString())}. Svaren är automatiskt framtagna och inte granskade av inköp. ${applies}`}
          </Text>
        </VStack>
        {turns.length === 0 ? (
          <Text>Det finns inga frågor och svar att skriva ut. Ställ en fråga i Fråga AI först.</Text>
        ) : (
          <VStack as="ol" role="list" gap={8} aria-label="Frågorna och svaren">
            {turns.map((turn, index) => (
              <PrintedTurn
                key={turn.id}
                turn={turn}
                number={index + 1}
                documents={documents}
                answers={notice.data?.published_answers ?? []}
              />
            ))}
          </VStack>
        )}
      </VStack>
    </VStack>
  );
}
