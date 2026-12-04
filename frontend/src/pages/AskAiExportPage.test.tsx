import { cleanup, fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AnswerView } from "../api/types";
import { saveConversations, type Turn } from "../components/ask/askAiState";
import { answerNotInDocument, companyUser, NOTICE_ID, noticeDetail, profileChatView, publishedAnswer, session } from "../test/fixtures";
import { baseRoutes, mockApi, renderApp } from "../test/render";
import { answerCitationLine, citationLine } from "./AskAiExportPage";

const answerInDocument: AnswerView = {
  ...answerNotInDocument,
  read: { documents_read: 1, documents_total: 2, pages_read: 16, pages_total: 16, unread_files: ["Ritning.dwg"] },
  answer: {
    answer: "Ni behöver en ansvarsförsäkring på minst 5 miljoner kronor. Försäkringsbeviset ska bifogas anbudet.",
    found_in_document: true,
    citations: [{ page: 4, quote: "Leverantören ska ha en ansvarsförsäkring", check: "verified", found_page: null, document: null, document_id: null }],
    answer_citations: [],
    suggest_formal_question: false,
  },
};

function storeConversation(key: string, turns: Turn[]) {
  saveConversations(session(companyUser).conversation_scope, { [key]: turns });
}

beforeEach(() => {
  window.sessionStorage.clear();
  vi.useFakeTimers({ toFake: ["Date"], shouldAdvanceTime: true });
  vi.setSystemTime(new Date("2026-10-05T10:00:00+02:00"));
});

afterEach(() => {
  vi.useRealTimers();
});

describe("The conversation as a document (decision 0014)", () => {
  it("prints the questions and answers about a notice, with the quotes and their pages", async () => {
    storeConversation(`notice:${NOTICE_ID}`, [
      { id: 1, question: "Vilka försäkringar måste vi ha?", answer: answerInDocument, rules: null, profile: null, error: null },
      { id: 2, question: "Får vi arbeta på helger?", answer: answerNotInDocument, rules: null, profile: null, error: null },
    ]);
    mockApi([...baseRoutes(companyUser), { method: "GET", path: `/api/notices/${NOTICE_ID}`, body: noticeDetail }]);
    const print = vi.spyOn(window, "print").mockImplementation(() => undefined);
    renderApp(`/fraga-ai/utskrift?amne=${encodeURIComponent(`notice:${NOTICE_ID}`)}`);

    expect(await screen.findByRole("heading", { level: 1, name: "Frågor och svar" })).toBeInTheDocument();
    expect(await screen.findByText(noticeDetail.title)).toBeInTheDocument();
    expect(screen.getByText(/^Från Anbudshjälpen 5 okt/u)).toHaveTextContent("inte granskade av inköp");
    const first = screen.getByRole("heading", { level: 2, name: "Fråga 1" }).closest("li");
    const second = screen.getByRole("heading", { level: 2, name: "Fråga 2" }).closest("li");
    if (!first || !second) throw new Error("expected two questions");
    expect(first).toHaveTextContent("Vilka försäkringar måste vi ha?");
    expect(first).toHaveTextContent("Ni behöver en ansvarsförsäkring på minst 5 miljoner kronor.");
    expect(first).toHaveTextContent("”Leverantören ska ha en ansvarsförsäkring” (s. 4)");
    expect(first).toHaveTextContent("1 av 2 dokument och 16 av 16 inlästa sidor. Filer som inte kunde läsas: Ritning.dwg.");
    expect(first).toHaveTextContent("Svar, regelbaserad motor, inte granskat av inköp");
    // An answer the document did not settle carries the line about the formal question.
    expect(second).toHaveTextContent("Ställ frågan i e-Avrop senast 16 oktober – då får alla leverantörer samma svar.");
    // The frame is not here: nothing but the document and its two buttons.
    expect(screen.queryByRole("navigation", { name: "Huvudmeny" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Skriv ut eller spara som PDF" }));
    expect(print).toHaveBeenCalledOnce();
  });

  it("restores this login after reload and clears a previous login for the same persona", async () => {
    const original = session(companyUser);
    let active = original;
    const question = "Vilka krav har vi gått igenom?";
    storeConversation("general", [{ id: 1, question, profile: profileChatView, rules: null, answer: null, error: null }]);
    mockApi([{ method: "GET", path: "/api/session", body: () => active }, ...baseRoutes(companyUser)]);
    const print = "/fraga-ai/utskrift?amne=general";
    renderApp(print);
    expect(await screen.findByText(question)).toBeInTheDocument();

    cleanup();
    active = session(companyUser, [], "andra-inloggningen");
    renderApp(print);
    expect(await screen.findByText(/Det finns inga frågor och svar att skriva ut/u)).toBeInTheDocument();
    expect(screen.queryByText(question)).not.toBeInTheDocument();
  });

  it("clears an open print view when another tab reports a new login for the same company", async () => {
    let active = session(companyUser);
    const question = "Vilka uppgifter har vi nyss lämnat?";
    storeConversation("general", [{ id: 1, question, profile: profileChatView, rules: null, answer: null, error: null }]);
    mockApi([{ method: "GET", path: "/api/session", body: () => active }, ...baseRoutes(companyUser)]);
    renderApp("/fraga-ai/utskrift?amne=general");
    expect(await screen.findByText(question)).toBeInTheDocument();

    active = session(companyUser, [], "andra-inloggningen");
    fireEvent(window, new StorageEvent("storage", { key: "anbudsklar.session-change", newValue: "nytt" }));
    expect(await screen.findByText(/Det finns inga frågor och svar att skriva ut/u)).toBeInTheDocument();
    expect(screen.queryByText(question)).not.toBeInTheDocument();
  });

  it("says when there is nothing to print", async () => {
    mockApi([...baseRoutes(companyUser)]);
    renderApp("/fraga-ai/utskrift?amne=general");

    expect(await screen.findByText("Det finns inga frågor och svar att skriva ut. Ställ en fråga i Fråga AI först.")).toBeInTheDocument();
    expect(screen.getByText("Reglerna för offentlig upphandling")).toBeInTheDocument();
  });

  it("words a citation's page by what the check found", () => {
    const base = { quote: "x", page: 5, found_page: null, document: null, document_id: null } as const;
    expect(citationLine({ ...base, check: "verified" })).toBe("s. 5");
    expect(citationLine({ ...base, check: "moved", found_page: 6 })).toBe("s. 6 (AI angav 5)");
    expect(citationLine({ ...base, check: "unverified" })).toBe("s. 5, hittades inte i underlaget");
    const documents = [
      { id: "a", filename: "Föreskrifter.pdf", page_count: 10, empty_pages: 0, is_fictitious: true },
      { id: "b", filename: "Bilaga 6.6 Krav.pdf", page_count: 3, empty_pages: 0, is_fictitious: true },
    ];
    expect(citationLine({ ...base, check: "verified", document_id: "b" }, documents)).toBe("s. 5 · Bilaga 6.6 Krav.pdf");
    const old = { ...documents[1]!, historical: true };
    expect(citationLine({ ...base, check: "verified", document: "Modellens namn.pdf", document_id: "b" }, [old]))
      .toBe("s. 5 · Bilaga 6.6 Krav.pdf (äldre dokumentversion)");
    expect(citationLine({ ...base, check: "verified", document: "Modellens namn.pdf", document_id: "c" }, documents))
      .toBe("s. 5 · dokument-id c");
  });

  it("words a quote of inköp's answer by its entry, or that it was not found (decision 0018)", () => {
    const quote = { answer: 1, quote: "Ja.", found_answer: null, answer_key: publishedAnswer.key } as const;
    expect(answerCitationLine({ ...quote, check: "verified" }, [publishedAnswer])).toBe(
      "inköps svar i e-Avrop, fråga 1 · besvarad 30 sep",
    );
    expect(answerCitationLine({ ...quote, check: "unverified" }, [publishedAnswer])).toBe("hittades inte bland inköps svar");
    expect(answerCitationLine({ ...quote, check: "verified" }, [])).toBe("hittades inte bland inköps svar");
  });
  it("prints a read-only profile answer with its source and without a save confirmation", async () => {
    const reply = "Antal anställda i er profil är 12.";
    const profile = { ...profileChatView, applied: false, changes: [], profile: null, fitting_notices: null, reply };
    storeConversation("general", [{ id: 1, question: "Hur många anställda har vi?", answer: null, rules: null, profile, error: null }]);
    mockApi(baseRoutes(companyUser));
    renderApp("/fraga-ai/utskrift?amne=general");

    expect(await screen.findByText(reply)).toBeInTheDocument();
    expect(screen.getByText(/^Från Anbudshjälpen/u)).toHaveTextContent("Uppgifterna kommer från er företagsprofil.");
    expect(screen.queryByText(/Ändringarna är sparade/u)).not.toBeInTheDocument();
  });

  it("prints a conversation with the profile: the message, the reply, what changed and the tools (decision 0025)", async () => {
    storeConversation("general", [
      { id: 1, question: "Vi har numera tolv anställda", answer: null, rules: null, profile: profileChatView, error: null },
    ]);
    mockApi(baseRoutes(companyUser));
    renderApp("/fraga-ai/utskrift?amne=general");

    expect(await screen.findByText("Reglerna för offentlig upphandling")).toBeInTheDocument();
    expect(screen.getByText(/^Från Anbudshjälpen/u)).toHaveTextContent("Ändringarna är sparade i profilen");
    const turn = screen.getByRole("heading", { level: 2, name: "Meddelande 1" }).closest("li");
    if (!turn) throw new Error("expected the message");
    expect(turn).toHaveTextContent("Jag uppdaterar antal anställda i er profil.");
    expect(turn).toHaveTextContent("Antal anställda12Förut: 5");
    expect(turn).toHaveTextContent("Verktyg: Hämta profilen · Sök CPV-koder · 0 kandidater · Tolka meddelandet · Spara profilen");
  });
});
