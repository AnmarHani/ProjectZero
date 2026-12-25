// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useTranslation } from "@plane/i18n";
import { Sentence } from "@/projectzero/i18n/sentence";

type Props = {
  field?: string;
  verb?: string;
  newValue?: string;
  person: ReactNode;
  value: ReactNode;
  /** What Plane writes for an event that has no sentence of its own in the catalogue. */
  action: ReactNode;
};

/** The name of the sentence. Plane's server tells most events as "updated" and leaves the new value empty when one was taken away. */
function eventName(field: string, verb: string, newValue: string): string {
  if (field === "archived_at") return newValue === "restore" ? "restored" : "archived";
  if (field === "intake") return newValue.toLowerCase();
  return verb === "updated" && newValue === "" ? "removed" : verb;
}

/** What happened to a work item, as one sentence per language. */
export function ItemSentence({ field = "", verb = "", newValue = "", person, value, action }: Props) {
  const { t } = useTranslation();
  const id = `pz-shell:inbox.${field}.${eventName(field, verb, newValue)}`;
  const isKnown = t(id, { person: "", value: "" }) !== id;
  const other = verb === "deleted" ? "pz-shell:inbox.other.deleted" : "pz-shell:inbox.other.updated";
  return <Sentence id={isKnown ? id : other} values={{ action }} parts={{ person, value }} />;
}
