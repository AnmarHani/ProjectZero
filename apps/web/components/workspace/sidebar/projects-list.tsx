/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState, useRef, useEffect } from "react";
import type { ReactNode } from "react"; // ORGDESK-PATCH(W5)
import { combine } from "@atlaskit/pragmatic-drag-and-drop/combine";
import { autoScrollForElements } from "@atlaskit/pragmatic-drag-and-drop-auto-scroll/element";
import { observer } from "mobx-react";
import { useParams, usePathname } from "next/navigation";
import { Collapsible } from "@makeplane/propel/components/collapsible";
import { MoreHorizontalOutline } from "@makeplane/propel/icons"; // ORGDESK-PATCH(W5)
// plane imports
import { useTranslation } from "@plane/i18n";
import { Icon } from "@makeplane/propel/components/icon";
import { ListItem, ListItemLabel } from "@makeplane/propel/components/list";
import { ListItemButton } from "@makeplane/propel/elements/list";
import { setToast } from "@plane/blocks/toast";
import { Loader } from "@plane/blocks/skeleton";
import { copyUrlToClipboard, cn, orderJoinedProjects } from "@plane/utils";
// hooks
import { useAppTheme } from "@/hooks/store/use-app-theme";
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import { useProject } from "@/hooks/store/use-project";
import { useProjectNavigationPreferences } from "@/hooks/use-navigation-preferences";
// plane web imports
import type { TProject } from "@plane/types";
// local imports
import { SidebarProjectsListItem } from "./projects-list-item";

// ORGDESK-PATCH(W5) begin
type Props = {
  /** The heading, what stands before it and the "+" at its end. */
  title: string;
  icon: ReactNode;
  add: ReactNode;
  /** The projects that are in no department, in the order of the person. */
  projectIds: string[];
  menuItems: (projectId: string) => ReactNode;
  /** The departments, which stand above them. */
  children?: ReactNode;
  /** Offers to add a first project. */
  isEmpty: boolean;
};

export const SidebarProjectsList = observer(function SidebarProjectsList(props: Props) {
  const { title, icon, add, projectIds: joinedProjects, menuItems, children, isEmpty } = props;
  // ORGDESK-PATCH(W5) end
  // states
  const [isAllProjectsListOpen, setIsAllProjectsListOpen] = useState(true);
  const [isScrolled, setIsScrolled] = useState(false); // scroll animation state
  // refs
  const containerRef = useRef<HTMLDivElement | null>(null);
  // store hooks
  const { t } = useTranslation();
  const { toggleCreateProjectModal } = useCommandPalette();
  const { preferences: projectPreferences } = useProjectNavigationPreferences();
  const { isExtendedProjectSidebarOpened, toggleExtendedProjectSidebar } = useAppTheme();

  const { loader, getPartialProjectById, updateProjectView } = useProject(); // ORGDESK-PATCH(W5)
  // router params
  const { workspaceSlug } = useParams();
  const pathname = usePathname();

  // Compute limited projects for main sidebar
  const displayedProjects = projectPreferences.showLimitedProjects
    ? joinedProjects.slice(0, projectPreferences.limitedProjectsCount)
    : joinedProjects;

  // Check if there are more projects to show
  const hasMoreProjects =
    projectPreferences.showLimitedProjects && joinedProjects.length > projectPreferences.limitedProjectsCount;

  const handleCopyText = (projectId: string) => {
    // oxlint-disable-next-line eslint-plugin-promise/always-return -- ORGDESK-PATCH(W5): Plane's own line
    copyUrlToClipboard(`${workspaceSlug}/projects/${projectId}/issues`).then(() => {
      setToast({
        type: "success",
        title: t("link_copied"),
        message: t("project_link_copied_to_clipboard"),
      });
    });
  };

  const handleOnProjectDrop = (
    sourceId: string | undefined,
    destinationId: string | undefined,
    shouldDropAtEnd: boolean
  ) => {
    if (!sourceId || !destinationId || !workspaceSlug) return;
    if (sourceId === destinationId) return;

    const joinedProjectsList: TProject[] = [];
    joinedProjects.map((projectId) => {
      const projectDetails = getPartialProjectById(projectId);
      if (projectDetails) joinedProjectsList.push(projectDetails);
    });

    const sourceIndex = joinedProjects.indexOf(sourceId);
    const destinationIndex = shouldDropAtEnd ? joinedProjects.length : joinedProjects.indexOf(destinationId);

    if (joinedProjectsList.length <= 0) return;

    const updatedSortOrder = orderJoinedProjects(sourceIndex, destinationIndex, sourceId, joinedProjectsList);
    if (updatedSortOrder != undefined)
      updateProjectView(workspaceSlug.toString(), sourceId, { sort_order: updatedSortOrder }).catch(() => {
        setToast({
          type: "error",
          title: t("error"),
          message: t("something_went_wrong"),
        });
      });
  };

  /**
   * Implementing scroll animation styles based on the scroll length of the container
   */
  useEffect(() => {
    const handleScroll = () => {
      if (containerRef.current) {
        const scrollTop = containerRef.current.scrollTop;
        setIsScrolled(scrollTop > 0);
      }
    };
    const currentContainerRef = containerRef.current;
    if (currentContainerRef) {
      currentContainerRef.addEventListener("scroll", handleScroll);
    }
    return () => {
      if (currentContainerRef) {
        currentContainerRef.removeEventListener("scroll", handleScroll);
      }
    };
  }, [containerRef]);

  useEffect(() => {
    const element = containerRef.current;

    if (!element) return;

    return combine(
      autoScrollForElements({
        element,
        canScroll: ({ source }) => source?.data?.dragInstanceId === "PROJECTS",
        getAllowedAxis: () => "vertical",
      })
    );
  }, [containerRef]);

  const toggleListDisclosure = (isOpen: boolean) => {
    setIsAllProjectsListOpen(isOpen);
    localStorage.setItem("isAllProjectsListOpen", isOpen.toString());
  };
  useEffect(() => {
    if (pathname.includes("projects")) {
      setIsAllProjectsListOpen(true);
      localStorage.setItem("isAllProjectsListOpen", "true");
    }
  }, [pathname]);
  return (
    <>
      <div
        ref={containerRef}
        className={cn({
          "border-t border-strong": isScrolled,
        })}
      >
        <>
          <Collapsible
            placement="sidebar"
            // the group marker lives on the root: CollapsibleHeader takes no className. The root extends into
            // the left gutter so absolutely positioned drag handles stay visible while the header and rows
            // keep the same start as other sidebar sections.
            render={
              <div className="group/projects-section -ml-3 w-[calc(100%+0.75rem)]! [&>div:first-child]:ml-3 [&>div:first-child]:w-[calc(100%-0.75rem)]!" />
            }
            open={isAllProjectsListOpen}
            onOpenChange={toggleListDisclosure}
            // ORGDESK-PATCH(W5) begin
            icon={icon}
            trigger={<bdi className="text-body-xs-semibold whitespace-nowrap text-secondary">{title}</bdi>}
            trailing={
              add && (
                <span className="hidden text-placeholder group-focus-within/projects-section:inline-flex group-hover/projects-section:inline-flex has-[[data-popup-open]]:inline-flex [@media(hover:none)]:inline-flex">
                  {add}
                </span>
              )
            }
            // ORGDESK-PATCH(W5) end
          >
            <div className="pl-3">
              <div className="flex w-full flex-col gap-px">
                {children /* ORGDESK-PATCH(W5) */}
                {loader === "init-loader" && (
                  <Loader className="w-full space-y-1.5">
                    {Array.from({ length: 4 }).map((_, index) => (
                      // oxlint-disable-next-line react/no-array-index-key
                      <Loader.Item key={index} height="28px" />
                    ))}
                  </Loader>
                )}
                {displayedProjects.map((projectId, index) => (
                  <SidebarProjectsListItem
                    key={projectId}
                    projectId={projectId}
                    handleCopyText={() => handleCopyText(projectId)}
                    projectListType={"JOINED"}
                    disableDrag={false}
                    disableDrop={false}
                    isLastChild={index === displayedProjects.length - 1}
                    handleOnProjectDrop={handleOnProjectDrop}
                    menuItems={menuItems(projectId)} // ORGDESK-PATCH(W5)
                  />
                ))}
                {hasMoreProjects && (
                  <ListItem density="comfortable">
                    <ListItemButton
                      type="button"
                      onClick={() => toggleExtendedProjectSidebar()}
                      id="extended-project-sidebar-toggle"
                      aria-label={t(
                        isExtendedProjectSidebarOpened
                          ? "aria_labels.projects_sidebar.close_extended_sidebar"
                          : "aria_labels.projects_sidebar.open_extended_sidebar"
                      )}
                    >
                      <Icon icon={MoreHorizontalOutline} />
                      <ListItemLabel>
                        {/* ORGDESK-PATCH(W5): "More" alone is the section below */}
                        {isExtendedProjectSidebarOpened ? t("sidebar.hide") : t("od-shell:navigation.more_projects")}
                      </ListItemLabel>
                    </ListItemButton>
                  </ListItem>
                )}
              </div>
            </div>
          </Collapsible>
        </>

        {isEmpty && ( // ORGDESK-PATCH(W5)
          <ListItem density="comfortable">
            <ListItemButton
              type="button"
              onClick={() => {
                toggleCreateProjectModal(true);
              }}
            >
              <ListItemLabel>{t("add_project")}</ListItemLabel>
            </ListItemButton>
          </ListItem>
        )}
      </div>
    </>
  );
});
