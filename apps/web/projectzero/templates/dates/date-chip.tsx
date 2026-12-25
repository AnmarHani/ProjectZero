/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Icon } from "@makeplane/propel/components/icon";
import { CalendarOutline, FormulaOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import type { RuleSentence } from "./use-rule-check";

type Props = {
  start?: string | null;
  due?: string | null;
  startWords?: RuleSentence;
  dueWords?: RuleSentence;
  /** The name of a variable, for a rule that was not checked yet. */
  nameOf: (key: string) => string;
  expanded: boolean;
  toggle: () => void;
};

/** Reuse checked sentences. Opening a long outline should never request one check per date. */
export function DateChip({ start, due, startWords, dueWords, nameOf, expanded, toggle }: Props) {
  const { t, currentLocale } = useTranslation();
  const label = t("pz-templates:editor.properties.dates");
  const chip = (part: string, value?: string | null, words?: RuleSentence) => {
    if (!value) return null;
    const fixed = /^\d{4}-\d{2}-\d{2}$/.test(value);
    const sentence = words?.locale === currentLocale && words.text === value ? words.sentence : null;
    return (
      <span className="inline-flex max-w-56 min-w-0 items-center gap-1" title={value}>
        <Icon icon={fixed ? CalendarOutline : FormulaOutline} />
        <span className="shrink-0">{part}</span>
        <bdi className="truncate">
          {fixed
            ? renderFormattedDate(value)
            : sentence || value.replace(/\{\{\s*([^{}]+?)\s*\}\}/g, (_, key) => nameOf(key))}
        </bdi>
      </span>
    );
  };
  return (
    <button
      type="button"
      className="flex max-w-full flex-wrap gap-2 rounded-sm px-2 py-1 text-body-xs-medium text-secondary hover:bg-layer-3"
      aria-expanded={expanded}
      onClick={toggle}
    >
      <span className={start || due ? "sr-only" : undefined}>{label}</span>
      {chip(t("pz-templates:editor.start"), start, startWords)}
      {chip(t("pz-templates:editor.due"), due, dueWords)}
    </button>
  );
}
