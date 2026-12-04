import { Button } from "@astryxdesign/core/Button";
import { Collapsible } from "@astryxdesign/core/Collapsible";
import { pixel, proportional, Table, type TableColumn } from "@astryxdesign/core/Table";
import { Text } from "@astryxdesign/core/Text";
import type { SearchableItem } from "@astryxdesign/core/Typeahead";
import { VisuallyHidden } from "@astryxdesign/core/VisuallyHidden";
import { VStack } from "@astryxdesign/core/VStack";
import { useId, useMemo, useState } from "react";
import { useIsPhone } from "../../lib/usePhone";
import styles from "./ChosenCodes.module.css";
import { cpvDivision, splitCpvChip } from "./profileDraft";

export interface ChosenCodesProps {
  /** The chosen codes, as the draft holds them ("Målning · 45442100"). */
  codes: readonly SearchableItem[];
  /** Every CPV division by code, for the group headings. */
  divisions: Record<string, string>;
  onRemove: (code: string) => void;
}

interface CodeRow extends Record<string, unknown> {
  code: string;
  label: string;
}

/** Sorting first keeps both the divisions and their codes in CPV order. */
function rowsByDivision(codes: readonly SearchableItem[]): Map<string, CodeRow[]> {
  const groups = new Map<string, CodeRow[]>();
  for (const item of [...codes].sort((a, b) => a.id.localeCompare(b.id))) {
    const division = cpvDivision(item.id);
    const group = groups.get(division);
    const row = splitCpvChip(item);
    if (group) group.push(row);
    else groups.set(division, [row]);
  }
  return groups;
}

function removeColumn(onRemove: (code: string) => void): TableColumn<CodeRow> {
  return {
    key: "remove",
    header: <VisuallyHidden>Åtgärd</VisuallyHidden>,
    width: pixel(112),
    align: "end",
    renderCell: (item) => (
      // The visible word is the children; `label` is the accessible name, which says which code goes.
      <Button label={`Ta bort ${item.label} · ${item.code}`} size="sm" variant="ghost" onClick={() => onRemove(item.code)}>
        Ta bort
      </Button>
    ),
  };
}

function columns(onRemove: (code: string) => void): TableColumn<CodeRow>[] {
  return [
    // Rendered by the table itself, not by renderCell: only then does a cut name show in full on hover.
    { key: "label", header: "Benämning", width: proportional(1, { minWidth: 0 }) },
    { key: "code", header: "CPV-kod", width: pixel(96) },
    removeColumn(onRemove),
  ];
}

/** On a phone a code column leaves the name too little room to wrap by words, so the code stands under the name. */
function phoneColumns(onRemove: (code: string) => void): TableColumn<CodeRow>[] {
  return [
    {
      key: "label",
      header: "Benämning och CPV-kod",
      width: proportional(1, { minWidth: 0 }),
      renderCell: (item) => (
        <VStack gap={0}>
          <Text>{item.label}</Text>
          <Text color="secondary" hasTabularNumbers>
            {item.code}
          </Text>
        </VStack>
      ),
    },
    removeColumn(onRemove),
  ];
}

function DivisionTable({ name, rows, columns, isPhone }: {
  name: string;
  rows: CodeRow[];
  columns: TableColumn<CodeRow>[];
  isPhone: boolean;
}) {
  const [isOpen, setOpen] = useState(true);
  return (
    <Collapsible
      isOpen={isOpen}
      onOpenChange={setOpen}
      chevronPosition="start"
      trigger={<Text weight="semibold">{`${name} · ${rows.length}`}</Text>}
    >
      {isOpen && (
        <Table data={rows} columns={columns} idKey="code" density="compact" textOverflow={isPhone ? "wrap" : "truncate"} />
      )}
    </Collapsible>
  );
}

/**
 * The chosen codes as a table grouped by CPV division (direction.md, principle "dense data = rows"): the name, then
 * the code in a column of its own so codes line up whatever the name's length, and a quiet "Ta bort" at the end.
 * A long name is cut to one line and shown in full on hover, so every row keeps one height. A phone has no hover,
 * so there the name wraps with the code under it. Chips in the search
 * field lost their shape past a handful of codes; rows grouped by area stay readable at twenty.
 */
export function ChosenCodes({ codes, divisions, onRemove }: ChosenCodesProps) {
  const headingId = useId();
  const isPhone = useIsPhone();
  const groups = useMemo(() => rowsByDivision(codes), [codes]);
  const tableColumns = useMemo(() => (isPhone ? phoneColumns : columns)(onRemove), [isPhone, onRemove]);
  if (codes.length === 0) {
    return <Text color="secondary">Inga koder valda ännu. Sök ovan eller tryck Föreslå koder.</Text>;
  }
  return (
    <VStack gap={2} role="group" aria-labelledby={headingId} className={styles.codes}>
      <Text id={headingId} weight="semibold">
        {`Era koder · ${codes.length}`}
      </Text>
      {Array.from(groups, ([division, rows]) => (
        <DivisionTable
          key={division}
          name={divisions[division] ?? `Område ${division.slice(0, 2)}`}
          rows={rows}
          columns={tableColumns}
          isPhone={isPhone}
        />
      ))}
    </VStack>
  );
}
