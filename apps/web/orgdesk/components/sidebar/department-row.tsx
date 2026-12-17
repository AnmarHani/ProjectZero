// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { Icon } from "@makeplane/propel/components/icon";
import { ListItem, ListItemLabel } from "@makeplane/propel/components/list";
import { ListItemButton, ListItemLink } from "@makeplane/propel/elements/list";
import { ChevronRightOutline, HierarchyOutline, RequestOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useAppTheme } from "@/hooks/store/use-app-theme";
import useLocalStorage from "@/hooks/use-local-storage";
import { useAccess } from "@/orgdesk/store/use-access";
import type { TDepartment } from "../departments/managed";

/** A department in the sidebar. It opens to what this person may open in it. */
export const DepartmentRow = observer(function DepartmentRow({ department }: { department: TDepartment }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const pathname = usePathname();
  const { toggleSidebar } = useAppTheme();
  const { can } = useAccess();

  const requestTypes = `/${workspaceSlug}/departments/${department.code}/request-types`;
  const isHere = pathname.startsWith(requestTypes);
  // Kept, so that it is still open after a reload.
  const { storedValue: isOpen, setValue: setIsOpen } = useLocalStorage(`od_department_open_${department.id}`, false);
  useEffect(() => {
    if (isHere) setIsOpen(true);
  }, [isHere, setIsOpen]);

  return (
    <div>
      <ListItem density="comfortable">
        <ListItemButton type="button" aria-expanded={!!isOpen} onClick={() => setIsOpen(!isOpen)}>
          <Icon icon={HierarchyOutline} />
          <ListItemLabel>
            <bdi>{department.name.label}</bdi>
          </ListItemLabel>
          <ChevronRightOutline
            className={cn(
              "ms-auto size-3.5 shrink-0 text-placeholder transition-transform rtl:-scale-x-100",
              isOpen && "rotate-90 rtl:scale-x-100"
            )}
          />
        </ListItemButton>
      </ListItem>
      {isOpen && (
        <div className="relative mt-1 mb-1.5 flex flex-col gap-px ps-6">
          <div className="absolute start-[15px] top-0 bottom-1 w-px bg-layer-3" />
          {can("dept.types.manage", { department: department.id }) ? (
            <ListItem density="compact">
              <ListItemLink
                href={requestTypes}
                render={<Link href={requestTypes} />}
                aria-current={isHere ? "page" : undefined}
                // On a phone the sidebar lies over the page.
                onClick={() => window.innerWidth < 768 && toggleSidebar()}
              >
                <Icon icon={RequestOutline} />
                <ListItemLabel>{t("od-request-types:title")}</ListItemLabel>
              </ListItemLink>
            </ListItem>
          ) : (
            <p className="px-2 py-1.5 text-body-xs-regular text-placeholder">{t("od-shell:navigation.nothing_here")}</p>
          )}
        </div>
      )}
    </div>
  );
});
