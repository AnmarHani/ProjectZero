// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TRequestType } from "../types";
import { FormTab } from "./form-tab";
import type { TBuilderLanguage } from "./texts-input";
import type { TTypeChange } from "./use-type-draft";

export type TBuilderTabProps = {
  type: TRequestType;
  change: (values: TTypeChange) => void;
  /** Of the texts that are shown and written. The page itself stays in the person's language. */
  language: TBuilderLanguage;
  /** Why the last save failed. */
  error: TOdError | null;
  readOnly: boolean;
};

/** The tabs of the builder, in order. Their names are in `od-request-types:tab`. */
export const BUILDER_TABS: { key: string; Component: ComponentType<TBuilderTabProps> }[] = [
  { key: "form", Component: FormTab },
];
