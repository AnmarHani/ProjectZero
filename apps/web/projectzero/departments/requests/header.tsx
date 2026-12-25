// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Button } from "@makeplane/propel/components/button";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { EIssueLayoutTypes } from "@plane/types";
import { cn } from "@plane/utils";
import { FiltersDropdown, LayoutSelection } from "@/components/issues/issue-layouts/filters";
import { useUser } from "@/hooks/store/user";
import useLocalStorage from "@/hooks/use-local-storage";
import { DisplayChoice } from "@/projectzero/components/display-choice";
import { openNewRequest } from "@/projectzero/components/requests/new-request/open";
import { useRequestTypes } from "@/projectzero/components/requests/new-request/use-request-types";
import { FILTERS, GROUPS } from "./groups";
import type { useRequests } from "./use-requests";

const LABELS = {
  status: "common.status",
  type: "pz-requests:type",
  team: "pz-department-requests:team",
  resolver: "pz-requests:resolver",
  priority: "common.priority",
  requester: "pz-requests:requester",
};

const LAYOUTS = [EIssueLayoutTypes.LIST, EIssueLayoutTypes.KANBAN, EIssueLayoutTypes.CALENDAR];

/** List, board or calendar. The browser remembers it for each person. */
export function useLayout() {
  const { data: user } = useUser();
  const { storedValue, setValue } = useLocalStorage(`pz-department-requests-layout-${user?.id}`, LAYOUTS[0]);
  return [LAYOUTS.find((layout) => layout === storedValue) ?? LAYOUTS[0], setValue] as const;
}

export function NewRequest({ department, type }: { department: string; type?: string }) {
  const { t } = useTranslation();
  const { data } = useRequestTypes();
  const types = data?.find((entry) => entry.department.id === department)?.types;
  if (!types?.length) return null;
  const first = types.find((entry) => entry.id === type) ?? types[0];
  return (
    <Button
      label={t("pz-requests:new")}
      variant="primary"
      size="md"
      stretch="auto"
      onClick={() => openNewRequest({ typeId: first.id })}
    />
  );
}

type FiltersProps = { list: ReturnType<typeof useRequests>; layout: ReturnType<typeof useLayout> };

export function Filters({ list, layout: [layout, setLayout] }: FiltersProps) {
  const { t } = useTranslation();
  return (
    <Row className="flex shrink-0 items-center gap-2 border-b border-subtle py-2">
      <div className="flex min-w-0 flex-1 items-center gap-1.5 overflow-x-auto">
        {FILTERS.map((key) => (
          <button
            type="button"
            key={key}
            aria-pressed={key === list.filter}
            onClick={() => list.choose("filter", key === "all" ? undefined : key)}
            className={cn(
              "flex h-7 shrink-0 cursor-pointer items-center gap-1.5 rounded-md border px-2 text-body-xs-medium outline-none hover:bg-layer-2-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset max-md:h-11",
              key === list.filter ? "border-accent-strong bg-layer-2 text-primary" : "border-subtle-1 text-secondary"
            )}
          >
            {t(`pz-department-requests:filter.${key}`)}
            <span className="text-tertiary tabular-nums">{list.counts?.[key] ?? "…"}</span>
          </button>
        ))}
        {(list.type || list.team) && (
          <Button
            label={t("pz-department-requests:clear")}
            size="sm"
            stretch="auto"
            variant="ghost"
            onClick={list.clear}
          />
        )}
      </div>
      {/* Plane's switch grows into the room it is given, which the filters need. */}
      <div className="shrink-0">
        <LayoutSelection layouts={LAYOUTS} selectedLayout={layout} onChange={setLayout} />
      </div>
      <FiltersDropdown title={t("common.display")} placement="bottom-end">
        <DisplayChoice
          label={t("common.group_by")}
          value={list.group}
          labels={LABELS}
          options={GROUPS}
          onChange={(value) => list.choose("group", value)}
        />
      </FiltersDropdown>
    </Row>
  );
}
