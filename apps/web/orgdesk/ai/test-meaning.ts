// SPDX-License-Identifier: AGPL-3.0-only

import type { TAiReport } from "@/orgdesk/services/ai-settings.service";

type TTranslate = (key: string, values: Record<string, number>) => string;

/** What the test means for the people who will use the assistant (TK-229). A sentence without its number is left out. */
export function whatItMeans(report: TAiReport, t: TTranslate): string[] {
  const { band, plan_seconds, context_tokens, lines, slots } = report;
  const said: string[] = [];
  if (plan_seconds !== null && band !== "unknown") {
    const minutes = Math.max(1, Math.round(plan_seconds / 60));
    if (band === "slow") said.push(t("od-ai-settings:test.plan_slow", { minutes }));
    else if (plan_seconds < 120) said.push(t("od-ai-settings:test.plan_seconds", { seconds: plan_seconds }));
    else said.push(t("od-ai-settings:test.plan_minutes", { minutes }));
  }
  if (context_tokens && lines) said.push(t("od-ai-settings:test.reading", { tokens: context_tokens, lines }));
  if (slots) said.push(t("od-ai-settings:test.people", { count: slots }));
  return said;
}
