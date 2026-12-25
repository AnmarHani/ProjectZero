// SPDX-License-Identifier: AGPL-3.0-only

import type { TLanguage } from "@plane/i18n";
import { PzApiService } from "./pz-api.service";

export type TFounder = {
  organization: string;
  first_name: string;
  last_name: string;
  email: string;
  password: string;
  language: TLanguage;
  timezone: string;
};

export const SETUP_STEPS = [
  "look",
  "language",
  "people",
  "departments",
  "teams",
  "sign_in",
  "email",
  "ai",
  "example",
  "way_back",
] as const;
export type TSetupStep = (typeof SETUP_STEPS)[number];

/** One progress for all who run the organization. The steps are those the reader may do. */
export type TSetupGuide = {
  steps: { key: TSetupStep; state: "done" | "skipped" | null }[];
  /** Whether the reminder on the start page was put away. */
  hidden: boolean;
};

export type TReadyDepartment = { key: string; name: string; types: string[]; is_there: boolean };
export type TNewDepartment = { manager: string } & ({ key: string } | { name: string });

/** Where the parts of the example are. Null stands for what this reader may not open. */
export type TExample = { project: string | null; request: string | null; dashboard: string | null };

/** What gets into the admin console. The server shows it this once. */
export type TWayBack = { password: string; address: string; codes: string[] };

/** The first person of a new server, before anybody can sign in, and then the guide through the setup. */
class SetupService extends PzApiService {
  isNeeded = () => this.call<{ needed: boolean }>("get", "/setup/").then(({ needed }) => needed);
  checkCode = (code: string) => this.call<void>("post", "/setup/code/", { code });
  found = (code: string, founder: TFounder) => this.call<{ slug: string }>("post", "/setup/", { code, ...founder });

  guide = () => this.call<TSetupGuide>("get", "/setup/guide/");
  mark = (step: TSetupStep, state: "done" | "skipped") =>
    this.call<TSetupGuide>("patch", "/setup/guide/", { step, state });
  hideReminder = () => this.call<TSetupGuide>("patch", "/setup/guide/", { hidden: true });

  readyDepartments = () =>
    this.call<{ results: TReadyDepartment[] }>("get", "/setup/departments/").then(({ results }) => results);
  addDepartments = (departments: TNewDepartment[], withTypes: boolean) =>
    this.call<void>("post", "/setup/departments/", { departments, with_types: withTypes });

  example = () => this.call<{ example: TExample | null }>("get", "/setup/example/").then(({ example }) => example);
  addExample = () => this.call<{ example: TExample }>("post", "/setup/example/").then(({ example }) => example);
  removeExample = () => this.call<void>("delete", "/setup/example/");

  hasWayBack = () => this.call<{ exists: boolean }>("get", "/setup/way-back/").then(({ exists }) => exists);
  makeWayBack = (email: string) => this.call<TWayBack>("post", "/setup/way-back/", { email });
}

export const setupService = new SetupService();
