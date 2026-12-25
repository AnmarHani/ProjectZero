// SPDX-License-Identifier: AGPL-3.0-only

import { useParams, usePathname, useSearchParams } from "next/navigation";
import { Icon } from "@makeplane/propel/components/icon";
import { FolderOutline } from "@makeplane/propel/icons";
import { DropIndicator } from "@plane/blocks/common";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { copyUrlToClipboard } from "@plane/utils";
import { SidebarProjectsListItem } from "@/components/workspace/sidebar/projects-list-item";
import { PeopleAndRolesMenuItem, useCanOpenPeopleAndRoles } from "@/projectzero/access/people-and-roles";
import { MoveItems } from "@/projectzero/places/move-items";
import { SaveProjectAsTemplate } from "@/projectzero/templates/save-as-item";
import { holdsPage, isMovable, typePath } from "@/projectzero/places/tree";
import { PLACES, useDrop } from "@/projectzero/places/use-drop";
import { useTree } from "@/projectzero/places/use-tree";
import type { TNode, TTreeDepartment } from "@/projectzero/services/place.service";
import { AddMenu } from "./add-menu";
import { FolderMenu } from "./folder-menu";
import { PlaceMenu } from "./place-menu";
import { PlaceContents, PlaceRow } from "./place-row";
import { useCloseOnPhone } from "./use-close-on-phone";
import { useOpenPlace } from "./use-open-place";

type Props = { node: TNode; department?: TTreeDepartment };

const halves = (height: number) => (height < 0.5 ? "before" : "after");
/** The middle of a folder is the way into it. Below an open one comes what is in it. */
const quarters = (height: number) => (height < 0.25 ? "before" : height > 0.75 ? "after" : "inside");
const upperQuarter = (height: number) => (height < 0.25 ? "before" : "inside");

/** What is in a department or a folder. */
export function PlaceNodes({ nodes, department }: { nodes: TNode[]; department?: TTreeDepartment }) {
  const { t } = useTranslation();
  if (nodes.length === 0)
    return <p className="px-2 py-1.5 text-body-xs-regular text-placeholder">{t("pz-shell:navigation.nothing_here")}</p>;
  return nodes.map((node) => {
    if (node.kind === "type") return department ? <TypeRow key={node.id} node={node} department={department} /> : null;
    const Row = node.kind === "folder" ? FolderRow : ProjectRow;
    return <Row key={node.id} node={node} department={department} />;
  });
}

function FolderRow({ node, department }: Props) {
  const { tree } = useTree();
  const nodes = node.children ?? [];
  const { isOpen, setIsOpen } = useOpenPlace(node.id, holdsPage(nodes, usePathname()));
  return (
    <div>
      <PlaceRow
        id={node.id}
        icon={<Icon icon={FolderOutline} />}
        label={node.label}
        isOpen={isOpen}
        onToggle={() => setIsOpen(!isOpen)}
        isDraggable={!!tree && isMovable(tree, node.id)}
        sideAt={isOpen ? upperQuarter : quarters}
      >
        <AddMenu
          name={node.label}
          can={node.can}
          department={department}
          folderId={node.id}
          onAdd={() => setIsOpen(true)}
        />
        <FolderMenu node={node} departmentId={department?.id} />
      </PlaceRow>
      {isOpen && (
        <PlaceContents>
          <PlaceNodes nodes={nodes} department={department} />
        </PlaceContents>
      )}
    </div>
  );
}

function TypeRow({ node, department }: Props & { department: TTreeDepartment }) {
  const { workspaceSlug } = useParams();
  const { tree } = useTree();
  const closeOnPhone = useCloseOnPhone();
  const canMove = !!tree && isMovable(tree, node.id);
  const base = `/${workspaceSlug}/departments/${department.code}`;
  const href = `${base}/${typePath(node)}`;
  const pathname = usePathname().replace(/\/$/, "");
  const type = useSearchParams().get("type");
  const isHere = pathname === href || (pathname === `${base}/requests` && type === node.id);
  const target = {
    kind: "type" as const,
    id: node.id,
    label: node.label,
    approvalStepsHref: node.can.includes("settings") ? `${href}?tab=approval` : undefined,
  };
  const canAccess = useCanOpenPeopleAndRoles(target);
  return (
    <PlaceRow
      id={node.id}
      icon={
        // Some icons are drawn by a word, which nobody should hear.
        <span aria-hidden="true" className="inline-flex shrink-0">
          <Logo logo={node.logo_props} size={16} />
        </span>
      }
      label={node.label}
      href={href}
      isHere={isHere}
      isDraggable={canMove}
      sideAt={halves}
    >
      {(canMove || canAccess) && (
        <PlaceMenu name={node.label}>
          <PeopleAndRolesMenuItem target={target} onOpen={closeOnPhone} />
          {canMove && <MoveItems id={node.id} />}
        </PlaceMenu>
      )}
    </PlaceRow>
  );
}

/** Plane's row of a project, which opens to its pages. What is dropped on it goes beside it in the same order. */
function ProjectRow({ node }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { tree } = useTree();
  const closeOnPhone = useCloseOnPhone();
  const { ref, side } = useDrop(node.id, halves);
  const target = {
    kind: "project" as const,
    id: node.id,
    label: node.label,
    displayKind: node.kind === "list" ? ("list" as const) : undefined,
  };

  const copyLink = async () => {
    await copyUrlToClipboard(`${workspaceSlug}/projects/${node.id}/issues`);
    setToast({ type: "success", title: t("link_copied"), message: t("project_link_copied_to_clipboard") });
  };

  return (
    <div ref={ref} className="relative">
      <DropIndicator classNames="absolute top-0" isVisible={side === "before"} />
      <SidebarProjectsListItem
        projectId={node.id}
        projectListType="JOINED"
        handleCopyText={() => void copyLink()}
        disableDrag={!tree || !isMovable(tree, node.id)}
        disableDrop
        dragInstanceId={PLACES}
        isLastChild={false}
        menuItems={
          <>
            <PeopleAndRolesMenuItem target={target} onOpen={closeOnPhone} />
            <SaveProjectAsTemplate projectId={node.id} />
            <MoveItems id={node.id} />
          </>
        }
      />
      <DropIndicator classNames="absolute bottom-0" isVisible={side === "after"} />
    </div>
  );
}
