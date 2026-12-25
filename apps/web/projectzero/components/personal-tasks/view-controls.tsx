// SPDX-License-Identifier: AGPL-3.0-only

import { MenuCheckboxItem, MenuSeparator } from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { EIssueLayoutTypes } from "@plane/types";
import { FiltersDropdown, LayoutSelection } from "@/components/issues/issue-layouts/filters";
import useLocalStorage from "@/hooks/use-local-storage";
import { DisplayChoice } from "@/projectzero/components/display-choice";
import { DEFAULT_DISPLAY, GROUP_BY, ORDER_BY } from "./groups";
import type { TDisplay } from "./groups";

const LABELS = {
  due_date: "common.order_by.due_date",
  priority: "common.priority",
  created: "common.order_by.last_created",
  title: "common.title",
  none: "common.none",
};

/** How this person looks at their tasks. The browser remembers it. */
export function usePersonalTaskDisplay() {
  const { storedValue, setValue } = useLocalStorage<TDisplay>("pz-personal-tasks-display", DEFAULT_DISPLAY);
  const display = { ...DEFAULT_DISPLAY, ...storedValue };
  return { display, setDisplay: (values: Partial<TDisplay>) => setValue({ ...display, ...values }) };
}

/** Plane's layout switch and Display menu, with the choices that fit a personal task. */
export function PersonalTaskViewControls() {
  const { t } = useTranslation();
  const { display, setDisplay } = usePersonalTaskDisplay();
  return (
    <div className="flex items-center gap-2">
      <LayoutSelection
        layouts={[EIssueLayoutTypes.LIST, EIssueLayoutTypes.KANBAN]}
        selectedLayout={display.layout}
        onChange={(layout) => setDisplay({ layout })}
      />
      <FiltersDropdown title={t("common.display")} placement="bottom-end">
        <DisplayChoice
          label={t("common.group_by")}
          value={display.groupBy}
          options={GROUP_BY}
          labels={LABELS}
          onChange={(groupBy) => setDisplay({ groupBy })}
        />
        <DisplayChoice
          label={t("common.order_by.label")}
          value={display.orderBy}
          options={ORDER_BY}
          labels={LABELS}
          onChange={(orderBy) => setDisplay({ orderBy })}
        />
        <MenuSeparator />
        <MenuCheckboxItem
          label={t("pz-personal:show_done")}
          checked={display.showDone}
          onCheckedChange={(showDone) => setDisplay({ showDone })}
        />
      </FiltersDropdown>
    </div>
  );
}
