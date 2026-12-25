// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { FiltersDropdown } from "@/components/issues/issue-layouts/filters";
import { useUser } from "@/hooks/store/user";
import useLocalStorage from "@/hooks/use-local-storage";
import { DisplayChoice } from "@/projectzero/components/display-choice";
import { DEFAULT_DISPLAY, GROUP_BY } from "./groups";
import type { TResolveDisplay } from "./groups";

const LABELS = {
  assignment: "pz-to-resolve:assignment",
  status: "common.status",
  type: "pz-requests:type",
  priority: "common.priority",
};

/** How this person looks at what there is to resolve. The browser remembers it for each person. */
export function useResolveDisplay() {
  const { data: currentUser } = useUser();
  const { storedValue, setValue } = useLocalStorage<TResolveDisplay>(
    `pz-to-resolve-display-${currentUser?.id}`,
    DEFAULT_DISPLAY
  );
  return { display: { ...DEFAULT_DISPLAY, ...storedValue }, setDisplay: setValue };
}

/** Plane's Display menu, with the choices that fit what there is to resolve. */
export function ResolveDisplayMenu() {
  const { t } = useTranslation();
  const { display, setDisplay } = useResolveDisplay();
  return (
    <FiltersDropdown title={t("common.display")} placement="bottom-end">
      <DisplayChoice
        label={t("common.group_by")}
        value={display.groupBy}
        options={GROUP_BY}
        labels={LABELS}
        onChange={(groupBy) => setDisplay({ groupBy })}
      />
    </FiltersDropdown>
  );
}
