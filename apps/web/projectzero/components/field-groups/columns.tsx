// SPDX-License-Identifier: AGPL-3.0-only

import { storedType } from "@/projectzero/fields/types";
import type { ReactElement } from "react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { useParams } from "next/navigation";
import { useVisibleTeams } from "@/projectzero/team-work/use-team-filter";
import { GroupOutline, DueDateOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { IGroupByColumn, TGroupedIssues, TSubGroupedIssues } from "@plane/types";
import { getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import { translateLiteral } from "@/projectzero/i18n/literal";
import { fieldIdOf, isFieldKey } from "../field-columns/keys";
import { usePageFields } from "../field-columns/use-page-fields";
import { dueDateBucketOf, formatDueDateBucket, isDueDateGroupKey, orderedDueDateGroups } from "./due-date";
import { fieldGroupColumns } from "../field-grouping/columns";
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
 * The headings of a list or a board grouped by a custom field, or undefined for Plane's own groups. A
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
  const { getUserDetails } = useMember();
  const { byId } = usePageFields();
  const { projectId } = useParams();
  const choices = useVisibleTeams(groupBy === "team" ? projectId?.toString() : undefined);
  if (groupBy === "team") {
    const names = new Map(choices.map((team) => [team.id, team.label]));
    const teamLabel = (id: string) =>
      id === NONE ? t("pz-team-work:no_team") : (names.get(id) ?? t("pz-team-work:team"));
    return orderedGroups(keysOf(grouped, level), "person", teamLabel).map((id) =>
      column(id, teamLabel(id), <GroupOutline className="size-3.5 shrink-0 text-tertiary" />)
    );
  }
  if (groupBy && isDueDateGroupKey(groupBy)) {
    const bucket = dueDateBucketOf(groupBy)!;
    const icon = <DueDateOutline className="size-3.5 shrink-0 text-tertiary" />;
    return orderedDueDateGroups(keysOf(grouped, level)).map((id) =>
      column(id, id === NONE ? t("pz-filters:due_date_none") : formatDueDateBucket(bucket, id, currentLocale), icon)
    );
  }
  const field = groupBy && isFieldKey(groupBy) ? byId[fieldIdOf(groupBy)] : undefined;
  const type = field && storedType(field);
  if (!groupBy || !field || !type || !GROUPED_TYPES.includes(type)) return undefined;
  keepEmptyGroup(groupBy, type);

  const Glyph = FIELD_ICONS[field.type];
  const columns = fieldGroupColumns(
    field,
    keysOf(grouped, level),
    currentLocale,
    translateLiteral("None"),
    (id) => getUserDetails(id)?.display_name ?? ""
  );
  return columns.map(({ id, name, color }) => {
    if (color) return column(id, name, <Swatch fill={color} />);
    if (field.type === "person" && id !== NONE) {
      const person = getUserDetails(id);
      return column(
        id,
        name,
        <Avatar size="xs" alt={name} fallback={name[0]?.toUpperCase()} src={getFileURL(person?.avatar_url ?? "")} />
      );
    }
    return column(id, name, <Glyph className="size-3.5 shrink-0 text-tertiary" />);
  });
}
