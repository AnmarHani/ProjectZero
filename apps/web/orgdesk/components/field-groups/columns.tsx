// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactElement } from "react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { DueDateOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { IGroupByColumn, TGroupedIssues, TSubGroupedIssues } from "@plane/types";
import { getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { useUser } from "@/hooks/store/user";
import { displayValue } from "@/orgdesk/fields/format";
import { FIELD_ICONS } from "@/orgdesk/fields/icons";
import type { TField } from "@/orgdesk/fields/types";
import { label } from "@/orgdesk/i18n/label";
import { translateLiteral } from "@/orgdesk/i18n/literal";
import { fieldIdOf, isFieldKey } from "../field-columns/keys";
import { usePageFields } from "../field-columns/use-page-fields";
import { dueDateBucketOf, formatDueDateBucket, isDueDateGroupKey, orderedDueDateGroups } from "./due-date";
import { GROUPED_TYPES, NONE, keepEmptyGroup, orderedGroups } from "./groups";

type TGrouped = TGroupedIssues | TSubGroupedIssues | undefined;

/** The groups that the server returned, at the level of the groups or of the sub-groups. */
const keysOf = (grouped: TGrouped, level: "group" | "sub"): string[] => {
  if (level === "group") return Object.keys(grouped ?? {});
  const keys = new Set<string>();
  for (const ids of Object.values(grouped ?? {})) {
    if (ids && !Array.isArray(ids)) for (const key of Object.keys(ids)) keys.add(key);
  }
  return [...keys];
};

const column = (id: string, name: string, icon: ReactElement): IGroupByColumn => ({ id, name, icon, payload: {} });

/**
 * The headings of a list or a board grouped by a custom field (FR-08.5), or undefined for Plane's own groups. A
 * dropdown and labels have a group for each option, in the order of the field, and a checkbox has Yes and No, so that
 * empty groups can show. A person, a date and a rating have the values that the list holds. Undefined too while the
 * fields load, and for a field that the reader may not see, which the list is not grouped by.
 *
 * No heading takes a dropped item: a field is changed on the item itself, where who may change it is known.
 */
export function useFieldGroupColumns(
  groupBy: string | null | undefined,
  grouped: TGrouped,
  level: "group" | "sub" = "group"
): IGroupByColumn[] | undefined {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { getUserDetails } = useMember();
  const { byId } = usePageFields();
  if (groupBy && isDueDateGroupKey(groupBy)) {
    const bucket = dueDateBucketOf(groupBy)!;
    const icon = <DueDateOutline className="size-3.5 shrink-0 text-tertiary" />;
    return orderedDueDateGroups(keysOf(grouped, level)).map((id) =>
      column(id, id === NONE ? t("od-filters:due_date_none") : formatDueDateBucket(bucket, id, currentLocale), icon)
    );
  }
  const field = groupBy && isFieldKey(groupBy) ? byId[fieldIdOf(groupBy)] : undefined;
  if (!groupBy || !field || !GROUPED_TYPES.includes(field.type)) return undefined;
  keepEmptyGroup(groupBy, field.type);

  const timeZone = currentUser?.user_timezone ?? "UTC";
  const Glyph = FIELD_ICONS[field.type];
  const none = (): IGroupByColumn => ({
    id: NONE,
    name: translateLiteral("None"),
    icon: <Glyph className="size-3.5 shrink-0 text-tertiary" />,
    payload: {},
  });
  switch (field.type) {
    case "dropdown":
    case "labels": {
      const held = new Set(keysOf(grouped, level));
      return [
        ...field.options
          .filter((option) => !option.archived || held.has(option.id))
          .map((option) => column(option.id, label(option.label, currentLocale), <Swatch fill={option.color} />)),
        none(),
      ];
    }
    case "checkbox":
      return ["True", "False"].map((id) =>
        column(
          id,
          displayValue(field, id === "True", currentLocale, timeZone),
          <Glyph className="size-3.5 shrink-0 text-tertiary" />
        )
      );
    case "person": {
      const nameOf = (id: string) => getUserDetails(id)?.display_name ?? "";
      return orderedGroups(keysOf(grouped, level), field.type, nameOf).map((id) => {
        if (id === NONE) return none();
        const person = getUserDetails(id);
        return column(
          id,
          nameOf(id),
          <Avatar
            size="xs"
            alt={person?.display_name}
            fallback={person?.display_name?.[0]?.toUpperCase()}
            src={getFileURL(person?.avatar_url ?? "")}
          />
        );
      });
    }
    default:
      return orderedGroups(keysOf(grouped, level), field.type).map((id) =>
        id === NONE
          ? none()
          : column(
              id,
              valueName(field, id, currentLocale, timeZone),
              <Glyph className="size-3.5 shrink-0 text-tertiary" />
            )
      );
  }
}

const valueName = (field: TField, id: string, locale: string, timeZone: string) =>
  displayValue(field, field.type === "rating" ? Number(id) : id, locale, timeZone);

/**
 * What a list or a board is grouped by, for drawing it. A custom field that the reader may not see, as a view saved by
 * someone else may name, is no grouping: the server does not group by it either. While the fields load, and when they
 * could not be loaded, the choice stays as it is.
 */
export function useSeenGroupBy<T extends string | null | undefined>(groupBy: T): T | null {
  const { byId, isLoading, error } = usePageFields();
  if (!groupBy || !isFieldKey(groupBy) || isLoading || error) return groupBy;
  const field = byId[fieldIdOf(groupBy)];
  return field && GROUPED_TYPES.includes(field.type) ? groupBy : null;
}
