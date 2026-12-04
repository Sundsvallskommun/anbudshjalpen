import { hashKey } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import type { ReviewRow } from "./rows";

const DIGEST = /^[0-9a-f]{64}$/u;

/** Identify the exact row reviewed, including its citations and their verification. */
async function fingerprint(row: ReviewRow, documentId: string): Promise<string> {
  const { item } = row;
  const value = item.section === "requirement"
    ? { ...item.value, answer_citation: item.value.answer_citation ?? null }
    : item.value;
  const content = hashKey([documentId, row.key, item.section, value]); // stable across JSON property order
  try {
    const bytes = await window.crypto.subtle.digest("SHA-256", new TextEncoder().encode(content));
    return Array.from(new Uint8Array(bytes), (byte) => byte.toString(16).padStart(2, "0")).join("");
  } catch {
    // Without Web Crypto the exact content can still be compared in memory. Never persist draft text.
    return content;
  }
}

interface RowVersion {
  token: string;
  saved: boolean;
}

/** Keep review marks in this browser without storing the buyer's unpublished text. */
export function useCheckedRows(checklistId: string, documentId: string, rows: readonly ReviewRow[]) {
  const storageKey = `anbudsklar:granskning:${checklistId}`;
  const [versions, setVersions] = useState<ReadonlyMap<ReviewRow, RowVersion>>(() => new Map());
  const [markedHere, setMarkedHere] = useState<ReadonlyMap<string, boolean>>(() => new Map());

  useEffect(() => {
    try {
      // Old marks identified only the row, without the content reviewed.
      window.localStorage.removeItem(storageKey);
    } catch { /* Storage is optional. */ }
  }, [storageKey]);

  useEffect(() => {
    let mounted = true;
    const read = async (row: ReviewRow): Promise<[ReviewRow, RowVersion]> => {
      const token = await fingerprint(row, documentId);
      let saved = false;
      try {
        saved = DIGEST.test(token) && window.localStorage.getItem(`${storageKey}:${token}`) === "1";
      } catch { /* The open page still holds any marks made here. */ }
      return [row, { token, saved }];
    };
    void Promise.all(rows.map(read)).then((entries) => {
      if (mounted) setVersions(new Map(entries));
    });
    return () => { mounted = false; };
  }, [documentId, rows, storageKey]);

  const checked = useMemo(() => {
    const keys = new Set<string>();
    for (const row of rows) {
      const version = versions.get(row);
      if (version && (markedHere.get(version.token) ?? version.saved)) keys.add(row.key);
    }
    return keys;
  }, [rows, versions, markedHere]);

  const setChecked = async (row: ReviewRow, isChecked: boolean) => {
    const token = versions.get(row)?.token ?? await fingerprint(row, documentId);
    setMarkedHere((previous) => new Map(previous).set(token, isChecked));
    if (!DIGEST.test(token)) return;
    try {
      // Each row has its own mark, so checking one cannot replace another tab's work.
      const key = `${storageKey}:${token}`;
      if (isChecked) window.localStorage.setItem(key, "1");
      else window.localStorage.removeItem(key);
    } catch { /* A private window can still keep the mark until navigation. */ }
  };

  return { checked, setChecked };
}
