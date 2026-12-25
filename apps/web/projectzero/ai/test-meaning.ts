// SPDX-License-Identifier: AGPL-3.0-only

import type { TAiReport } from "@/projectzero/services/ai-settings.service";

type TTranslate = (key: string, values: Record<string, number>) => string;

/** What the test means for the people who will use the assistant. A sentence without its number is left out. */
export function whatItMeans(report: TAiReport, t: TTranslate): string[] {
  const { band, plan_seconds, context_tokens, lines, slots } = report;
  const said: string[] = [];
  if (typeof plan_seconds === "number" && plan_seconds > 0 && band && band !== "unknown") {
    if (plan_seconds < 90) said.push(t("pz-ai-settings:test.plan_seconds", { seconds: plan_seconds }));
    else said.push(t("pz-ai-settings:test.plan_minutes", { minutes: Math.round(plan_seconds / 30) / 2 }));
    if (band === "slow") said.push(t("pz-ai-settings:test.plan_slow", {}));
  }
  if (report.schema_ok === false) said.push(t("pz-ai-settings:test.no_schema", {}));
  if (context_tokens && lines) said.push(t("pz-ai-settings:test.reading", { tokens: context_tokens, lines }));
  if (slots) said.push(t("pz-ai-settings:test.people", { count: slots }));
  return said;
}
