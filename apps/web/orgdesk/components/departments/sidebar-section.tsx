// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { Collapsible } from "@makeplane/propel/components/collapsible";
import { Icon } from "@makeplane/propel/components/icon";
import { ListItem, ListItemLabel } from "@makeplane/propel/components/list";
import { ListItemButton, ListItemLink } from "@makeplane/propel/elements/list";
import { ChevronRightOutline, HierarchyOutline, RequestOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useAppTheme } from "@/hooks/store/use-app-theme";
import useLocalStorage from "@/hooks/use-local-storage";
import { useAccess } from "@/orgdesk/store/use-access";
import { managedDepartments } from "./managed";
import type { TDepartment } from "./managed";

const DepartmentRow = observer(function DepartmentRow({ department }: { department: TDepartment }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const pathname = usePathname();
  const { toggleSidebar } = useAppTheme();

  const requestTypes = `/${workspaceSlug}/departments/${department.code}/request-types`;
  const isHere = pathname.startsWith(requestTypes);
  const [isOpen, setIsOpen] = useState(isHere);
  useEffect(() => {
    if (isHere) setIsOpen(true);
  }, [isHere]);

  return (
    <div>
      <ListItem density="comfortable">
        <ListItemButton type="button" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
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
        </div>
      )}
    </div>
  );
});

/** Absent for everybody who manages no department. */
export function OrgdeskDepartmentsSection() {
  const { t } = useTranslation();
  const { me } = useAccess();
  const { storedValue: isOpen, setValue: setIsOpen } = useLocalStorage("is_departments_menu_open", true);

  const departments = managedDepartments(me);
  if (departments.length === 0) return null;

  return (
    <Collapsible
      placement="sidebar"
      open={!!isOpen}
      onOpenChange={setIsOpen}
      trigger={
        <span className="text-body-xs-semibold whitespace-nowrap text-tertiary">{t("od-units:departments.title")}</span>
      }
    >
      <div className="flex w-full flex-col gap-px">
        {departments.map((department) => (
          <DepartmentRow key={department.id} department={department} />
        ))}
      </div>
    </Collapsible>
  );
}
