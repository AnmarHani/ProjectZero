// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams, usePathname, useSearchParams } from "next/navigation";
import { Icon } from "@makeplane/propel/components/icon";
import { ListItem, ListItemLabel } from "@makeplane/propel/components/list";
import { ListItemLink } from "@makeplane/propel/elements/list";
import { MenuItem } from "@makeplane/propel/components/menu";
import { HierarchyOutline, RequestOutline, SettingsOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { PeopleAndRolesMenuItem, useCanOpenPeopleAndRoles } from "@/projectzero/access/people-and-roles";
import { holdsPage } from "@/projectzero/places/tree";
import type { TTreeDepartment } from "@/projectzero/services/place.service";
import { useAccess } from "@/projectzero/store/use-access";
import { AddMenu } from "./add-menu";
import { PlaceNodes } from "./nodes";
import { PlaceMenu } from "./place-menu";
import { PlaceContents, PlaceRow } from "./place-row";
import { useCloseOnPhone } from "./use-close-on-phone";
import { useOpenPlace } from "./use-open-place";

const inside = () => "inside" as const;

/** A department in the sidebar. Its name opens its home page, and its arrow what this person may open in it. */
export function DepartmentRow({ department }: { department: TTreeDepartment }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { me, can: hasPermission } = useAccess();
  const closeOnPhone = useCloseOnPhone();
  const { id, code, label, can, children } = department;
  const pathname = usePathname().replace(/\/$/, "");
  const home = `/${workspaceSlug}/departments/${code}`;
  const ownPages = `${home}/`;
  const requests = `${ownPages}requests`;
  const type = useSearchParams().get("type");
  const { isOpen, setIsOpen } = useOpenPlace(id, pathname.startsWith(ownPages) || holdsPage(children, pathname));

  const buildsTypes = can.includes("add_type");
  const opensSettings =
    (can.includes("settings") || hasPermission("dept.structure.manage", { department: id })) &&
    !!me?.settings_pages.includes("departments");
  const target = { kind: "department" as const, id, label };
  const canAccess = useCanOpenPeopleAndRoles(target);

  return (
    <div>
      <PlaceRow
        id={id}
        icon={<Icon icon={HierarchyOutline} />}
        label={label}
        href={home}
        isHere={pathname === home}
        isOpen={isOpen}
        onToggle={() => setIsOpen(!isOpen)}
        sideAt={inside}
      >
        <AddMenu name={label} can={can} department={department} onAdd={() => setIsOpen(true)} />
        {(buildsTypes || opensSettings || canAccess) && (
          <PlaceMenu name={label}>
            <PeopleAndRolesMenuItem target={target} onOpen={closeOnPhone} />
            {buildsTypes && (
              <MenuItem
                icon={<Icon icon={RequestOutline} />}
                label={t("pz-request-types:title")}
                render={<Link href={`${ownPages}request-types`} />}
                onClick={closeOnPhone}
              />
            )}
            {opensSettings && (
              <MenuItem
                icon={<Icon icon={SettingsOutline} />}
                label={t("settings")}
                render={<Link href={`/${workspaceSlug}/settings/departments/${id}`} />}
                onClick={closeOnPhone}
              />
            )}
          </PlaceMenu>
        )}
      </PlaceRow>
      {isOpen && (
        <PlaceContents>
          {department.requests && (
            <ListItem density="comfortable">
              <ListItemLink
                href={requests}
                render={<Link href={requests} />}
                aria-current={pathname === requests && !type ? "page" : undefined}
                onClick={closeOnPhone}
              >
                <Icon icon={RequestOutline} />
                <ListItemLabel>{t("pz-requests:requests")}</ListItemLabel>
                <span className="text-body-xs-medium text-tertiary tabular-nums">{department.requests.open}</span>
              </ListItemLink>
            </ListItem>
          )}
          {(children.length > 0 || !department.requests) && <PlaceNodes nodes={children} department={department} />}
        </PlaceContents>
      )}
    </div>
  );
}
