// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, useContext, useMemo } from "react";
import useSWR from "swr";
import { API_BASE_URL } from "@plane/constants";
import { apiReferenceService } from "@/projectzero/services/api-reference.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { areaNames, groupsOf, operationsOf } from "./model";
import { indexOf } from "./search";
import type { TDocument, TLanguage } from "./types";

/** Where the app and its addresses are. */
export const serverHere = () => API_BASE_URL || window.location.origin;

const readable = (document: TDocument) => {
  const operations = operationsOf(document);
  const names = { en: areaNames(document, "en"), ar: areaNames(document, "ar") };
  return {
    info: document.info,
    shapes: document.components.schemas,
    operations,
    groups: groupsOf(document, operations),
    names,
    entries: indexOf(operations, [names.en, names.ar]),
  };
};
export type TReference = ReturnType<typeof readable>;

/** The whole reference, once for as long as the page is open. It is the same for everybody. */
export function useLoadedReference(isWanted: boolean) {
  const { data, error, mutate } = useSWR<TDocument, TPzError>(
    isWanted ? "pz-api-reference" : null,
    apiReferenceService.load,
    { revalidateOnFocus: false, revalidateIfStale: false }
  );
  return { reference: useMemo(() => data && readable(data), [data]), error, retry: mutate };
}

type TShown = {
  reference: TReference;
  language: TLanguage;
  /** The address of an operation, or of the guide. */
  hrefOf: (id?: string) => string;
};
export const ReferenceContext = createContext<TShown | undefined>(undefined);

export function useReference(): TShown {
  const shown = useContext(ReferenceContext);
  if (!shown) throw new Error("Outside the API reference");
  return shown;
}
