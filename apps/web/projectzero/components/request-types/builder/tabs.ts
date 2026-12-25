// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import type { TProblem, TRequestType } from "../types";
import { ApprovalTab } from "./approval-tab";
import { FormTab } from "./form-tab";
import { HelpLinksTab } from "./help-links-tab";
import { PeopleTab } from "./people-tab";
import { TimeTargetsTab } from "./time-targets-tab";
import { SettingsTab } from "./settings-tab";
import type { TBuilderLanguage } from "./texts-input";
import type { TTypeChange } from "./use-type-draft";

export type TBuilderTabProps = {
  type: TRequestType;
  change: (values: TTypeChange) => void;
  /** Of the texts that are shown and written. The page itself stays in the person's language. */
  language: TBuilderLanguage;
  /** For what is not part of the draft and applies at once. Throws the refusal. */
  run: (call: () => Promise<TRequestType>) => Promise<void>;
  /** Why the draft could not be saved or published. */
  problems: TProblem[];
  openTab: (key: string) => void;
  readOnly: boolean;
};

/** The tabs of the builder, in order. Their names are in `pz-request-types:tab`. */
export const BUILDER_TABS: { key: string; Component: ComponentType<TBuilderTabProps> }[] = [
  { key: "form", Component: FormTab },
  { key: "approval", Component: ApprovalTab },
  { key: "people", Component: PeopleTab },
  { key: "targets", Component: TimeTargetsTab },
  { key: "help_links", Component: HelpLinksTab },
  { key: "settings", Component: SettingsTab },
];
