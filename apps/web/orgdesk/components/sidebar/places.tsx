// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { xor } from "lodash-es";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { WorkspaceAvatar } from "@makeplane/propel/components/workspace-avatar";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { SidebarProjectsList } from "@/components/workspace/sidebar/projects-list";
import { useProject } from "@/hooks/store/use-project";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { PeopleAndRolesMenuItem, useCanOpenPeopleAndRoles } from "@/orgdesk/access/people-and-roles";
import { MoveItems } from "@/orgdesk/places/move-items";
import { SaveProjectAsTemplate } from "@/orgdesk/templates/save-as-item";
import { projectsOf } from "@/orgdesk/places/tree";
import { useTree } from "@/orgdesk/places/use-tree";
import { AddMenu } from "./add-menu";
import { DepartmentRow } from "./department-row";
import { MoreSection } from "./more-section";
import { PlaceMenu } from "./place-menu";
import { useCloseOnPhone } from "./use-close-on-phone";

/**
 * The sidebar below a person's own pages: the organization by its name, with the departments they may open and then
 * the projects that are in none, and "More". Absent for somebody who has nothing there and cannot add anything.
 */
export const OrgdeskPlaces = observer(function OrgdeskPlaces() {
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const { joinedProjectIds, loader } = useProject();
  const { tree, error, reload } = useTree();
  const closeOnPhone = useCloseOnPhone();
  const name = currentWorkspace?.name ?? "";
  const orgTarget = { kind: "organization" as const, label: name };
  const canOrgAccess = useCanOpenPeopleAndRoles(orgTarget);

  // A project was made, archived or left somewhere else in the app.
  const unlike = tree && loader === "loaded" ? xor(joinedProjectIds, projectsOf(tree)).join() : "";
  useEffect(() => {
    if (unlike) void reload();
  }, [unlike, reload]);

  const isEmpty = !!tree && tree.departments.length === 0 && tree.projects.length === 0;
  if (isEmpty && tree.can.length === 0 && !canOrgAccess) return null;

  const shared = new Set(tree?.projects.map(({ id }) => id));
  const sharedNodes = new Map(tree?.projects.map((node) => [node.id, node]));
  // Without the tree the projects can still be opened.
  const projectIds = tree || !error ? joinedProjectIds.filter((id) => shared.has(id)) : joinedProjectIds;
  const hasAdd = !!tree?.can.length;

  return (
    <>
      <SidebarProjectsList
        title={name}
        icon={
          <WorkspaceAvatar size="xs" src={getFileURL(currentWorkspace?.logo_url ?? "")} alt={name} aria-hidden="true" />
        }
        add={
          (hasAdd || canOrgAccess) && (
            <span className="inline-flex items-center gap-0.5">
              {hasAdd && tree && <AddMenu name={name} can={tree.can} />}
              {canOrgAccess && (
                <PlaceMenu name={name}>
                  <PeopleAndRolesMenuItem target={orgTarget} onOpen={closeOnPhone} />
                </PlaceMenu>
              )}
            </span>
          )
        }
        projectIds={projectIds}
        menuItems={(id) => {
          const node = sharedNodes.get(id);
          return (
            <>
              <PeopleAndRolesMenuItem
                target={{
                  kind: "project",
                  id,
                  label: node?.label,
                  displayKind: node?.kind === "list" ? "list" : undefined,
                }}
                onOpen={closeOnPhone}
              />
              <SaveProjectAsTemplate projectId={id} />
              <MoveItems id={id} />
            </>
          );
        }}
        isEmpty={isEmpty && tree.can.includes("add_project")}
      >
        {tree?.departments.map((department) => (
          <DepartmentRow key={department.id} department={department} />
        ))}
        {!tree && !error && (
          <Loader className="w-full space-y-1.5">
            {["first", "second", "third"].map((key) => (
              <Loader.Item key={key} height="28px" />
            ))}
          </Loader>
        )}
        {!tree && error && (
          <div role="alert" className="flex flex-col items-start gap-2 px-2 py-1.5">
            <p className="text-body-xs-regular text-tertiary">{t("od-places:could_not_load")}</p>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void reload()}
            />
          </div>
        )}
      </SidebarProjectsList>
      <MoreSection />
    </>
  );
});
