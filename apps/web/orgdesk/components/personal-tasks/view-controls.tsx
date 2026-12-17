// SPDX-License-Identifier: AGPL-3.0-only

import {
  MenuCheckboxItem,
  MenuRadioGroup,
  MenuRadioItem,
  MenuSeparator,
  MenuSubmenu,
  MenuSubmenuContent,
  MenuSubmenuTrigger,
} from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { EIssueLayoutTypes } from "@plane/types";
import { FiltersDropdown, LayoutSelection } from "@/components/issues/issue-layouts/filters";
import { DisplayFilterCurrentValue } from "@/components/issues/issue-layouts/filters/header/display-filters/current-value";
import useLocalStorage from "@/hooks/use-local-storage";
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
  const { storedValue, setValue } = useLocalStorage<TDisplay>("od-personal-tasks-display", DEFAULT_DISPLAY);
  const display = { ...DEFAULT_DISPLAY, ...storedValue };
  return { display, setDisplay: (values: Partial<TDisplay>) => setValue({ ...display, ...values }) };
}

type ChoiceProps<T extends keyof typeof LABELS> = {
  label: string;
  value: T;
  options: readonly T[];
  onChange: (value: T) => void;
};

function Choice<T extends keyof typeof LABELS>({ label, value, options, onChange }: ChoiceProps<T>) {
  const { t } = useTranslation();
  return (
    <MenuSubmenu>
      <MenuSubmenuTrigger
        label={label}
        trailing={<DisplayFilterCurrentValue>{t(LABELS[value])}</DisplayFilterCurrentValue>}
      />
      <MenuSubmenuContent>
        <MenuRadioGroup value={value} onValueChange={onChange}>
          {options.map((option) => (
            <MenuRadioItem key={option} value={option} label={t(LABELS[option])} />
          ))}
        </MenuRadioGroup>
      </MenuSubmenuContent>
    </MenuSubmenu>
  );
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
        <Choice
          label={t("common.group_by")}
          value={display.groupBy}
          options={GROUP_BY}
          onChange={(groupBy) => setDisplay({ groupBy })}
        />
        <Choice
          label={t("common.order_by.label")}
          value={display.orderBy}
          options={ORDER_BY}
          onChange={(orderBy) => setDisplay({ orderBy })}
        />
        <MenuSeparator />
        <MenuCheckboxItem
          label={t("od-personal:show_done")}
          checked={display.showDone}
          onCheckedChange={(showDone) => setDisplay({ showDone })}
        />
      </FiltersDropdown>
    </div>
  );
}
