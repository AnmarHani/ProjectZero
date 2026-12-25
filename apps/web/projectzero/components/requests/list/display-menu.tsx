// SPDX-License-Identifier: AGPL-3.0-only

import { MenuCheckboxItem, MenuSeparator } from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { FiltersDropdown } from "@/components/issues/issue-layouts/filters";
import { useUser } from "@/hooks/store/user";
import useLocalStorage from "@/hooks/use-local-storage";
import { DisplayChoice } from "@/projectzero/components/display-choice";
import { DEFAULT_DISPLAY, GROUP_BY, ORDER_BY } from "./groups";
import type { TDisplay } from "./groups";

const LABELS = {
  stage: "pz-requests:stage",
  status: "common.status",
  type: "pz-requests:type",
  department: "pz-requests:department",
  none: "common.none",
  created: "common.order_by.last_created",
  updated: "common.order_by.last_updated",
  title: "common.title",
};

/** How this person looks at their requests. The browser remembers it for each person. */
export function useRequestDisplay() {
  const { data: currentUser } = useUser();
  const { storedValue, setValue } = useLocalStorage<TDisplay>(
    `pz-requests-display-${currentUser?.id}`,
    DEFAULT_DISPLAY
  );
  const display = { ...DEFAULT_DISPLAY, ...storedValue };
  return { display, setDisplay: (values: Partial<TDisplay>) => setValue({ ...display, ...values }) };
}

/** Plane's Display menu, with the choices that fit a request. */
export function RequestDisplayMenu() {
  const { t } = useTranslation();
  const { display, setDisplay } = useRequestDisplay();
  return (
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
        label={t("pz-requests:show_closed")}
        checked={display.showClosed}
        onCheckedChange={(showClosed) => setDisplay({ showClosed })}
      />
    </FiltersDropdown>
  );
}
