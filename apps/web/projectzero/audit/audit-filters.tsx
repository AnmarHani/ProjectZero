// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { addDays } from "date-fns";
import { sortBy } from "lodash-es";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
import {
  BuildingOutline,
  CalendarOutline,
  HierarchyOutline,
  HistoryOutline,
  ProjectsOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { FilterAdapter, FilterInstance } from "@plane/shared-state";
import { COMPARISON_OPERATOR, EQUALITY_OPERATOR, FILTER_FIELD_TYPE } from "@plane/types";
import type { IFilterOption, TFilterExpression } from "@plane/types";
import {
  createFilterConfig,
  createFilterFieldConfig,
  extractConditions,
  getFileURL,
  getSupportedDateOperators,
} from "@plane/utils";
import { FiltersRow } from "@/components/rich-filters/filters-row";
import { nameOf } from "@/projectzero/people/people-table";
import { accessService } from "@/projectzero/services/access.service";
import { auditService } from "@/projectzero/services/audit.service";
import type { TAuditFilters } from "@/projectzero/services/audit.service";
import { useServiceAccounts } from "@/projectzero/people/use-service-accounts";
import { peopleService } from "@/projectzero/services/people.service";

type TProperty = "actor" | "action" | "place" | "day";
/** What was chosen in the row. A day is one date or the first and the last one. */
type TChosen = Partial<Record<TProperty, string | string[]>>;

class ChosenAdapter extends FilterAdapter<TProperty, TChosen> {
  toInternal = () => null;
  toExternal = (expression: TFilterExpression<TProperty> | null) =>
    Object.fromEntries(
      (expression ? extractConditions(expression) : []).map(({ property, value }) => [property, value])
    ) as TChosen;
}

/** Midnight at the start of a day like "2026-12-17", in the time zone of the reader's device. */
const startOf = (day: string) => new Date(`${day}T00:00`);

const asFilters = ({ day, ...chosen }: TChosen): TAuditFilters => {
  const [first, last = first] = [day ?? []].flat();
  return {
    ...(chosen as TAuditFilters),
    ...(first && last && { from: startOf(first).toISOString(), to: addDays(startOf(last), 1).toISOString() }),
  };
};

/** Plane's filter row with what the log can be searched for. */
export function AuditFilters({ onChange }: { onChange: (filters: TAuditFilters) => void }) {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const { data: people } = useSWR(["pz-people", workspaceSlug], () => peopleService.list(workspaceSlug));
  const accounts = useServiceAccounts();
  const { data: places } = useSWR("pz-places", accessService.places);
  const { data: actions } = useSWR("pz-audit-actions", auditService.actions);
  const [filter] = useState(
    () =>
      new FilterInstance<TProperty, TChosen>({
        adapter: new ChosenAdapter(),
        options: { visibility: { autoSetVisibility: false, isVisibleOnMount: true } },
        onExpressionChange: (chosen) => onChange(asFilters(chosen)),
      })
  );

  useEffect(() => {
    const oneOf = (id: TProperty, icon: typeof UserOutline, options: IFilterOption<string>[]) =>
      createFilterConfig<TProperty>({
        id,
        label: t(`pz-audit:filter.${id}`),
        icon,
        isEnabled: options.length > 0,
        supportedOperatorConfigsMap: new Map([
          [
            EQUALITY_OPERATOR.EXACT,
            createFilterFieldConfig<typeof FILTER_FIELD_TYPE.SINGLE_SELECT, string>({
              type: FILTER_FIELD_TYPE.SINGLE_SELECT,
              isOperatorEnabled: true,
              getOptions: () => options,
            }),
          ],
        ]),
      });
    filter.configManager.registerAll([
      oneOf(
        "actor",
        UserOutline,
        sortBy(
          [...(people ?? []).map(({ member }) => member).filter(({ is_bot }) => !is_bot), ...accounts].map((member) => {
            const name = nameOf(member);
            const picture = getFileURL(member.avatar_url ?? "");
            return {
              id: member.id,
              value: member.id,
              label: name,
              icon: <Avatar size="2xs" src={picture} alt="" fallback={name[0]?.toUpperCase()} />,
            };
          }),
          "label"
        )
      ),
      oneOf(
        "action",
        HistoryOutline,
        (actions ?? []).map(({ name, label }) => ({ id: name, value: name, label }))
      ),
      oneOf("place", HierarchyOutline, [
        {
          id: "organization",
          value: JSON.stringify({ organization: true }),
          label: t("pz-roles:organization"),
          icon: <BuildingOutline className="size-4" />,
        },
        ...(places ?? []).map(({ kind, id, label }) => ({
          id: `${kind}:${id}`,
          value: JSON.stringify({ [kind]: id }),
          label,
          icon:
            kind === "department" ? <HierarchyOutline className="size-4" /> : <ProjectsOutline className="size-4" />,
        })),
      ]),
      createFilterConfig<TProperty>({
        id: "day",
        label: t("pz-audit:filter.day"),
        icon: CalendarOutline,
        isEnabled: true,
        supportedOperatorConfigsMap: getSupportedDateOperators({
          isEnabled: true,
          allowedOperators: new Set([EQUALITY_OPERATOR.EXACT, COMPARISON_OPERATOR.RANGE]),
        }),
      }),
    ]);
  }, [filter, people, accounts, places, actions, t]);

  return <FiltersRow filter={filter} variant="modal" />;
}
