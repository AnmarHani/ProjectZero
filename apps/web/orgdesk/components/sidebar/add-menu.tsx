// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams } from "next/navigation";
import { Icon } from "@makeplane/propel/components/icon";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import {
  AddOutline,
  CheckDoneOutline,
  FolderOutline,
  HierarchyOutline,
  ProjectsOutline,
  RequestOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { CreateProjectModal } from "@/components/project/create-project-modal";
import { useAppRouter } from "@/hooks/use-app-router";
import { CreateTypeDialog } from "@/orgdesk/components/request-types/create-dialog";
import { UnitForm } from "@/orgdesk/org/unit-form";
import { FolderForm } from "@/orgdesk/places/folder-form";
import { unitService } from "@/orgdesk/services/unit.service";
import type { TTreeDepartment } from "@/orgdesk/services/place.service";
import { useCloseOnPhone } from "./use-close-on-phone";

/** In the order of the menu, under the words of the server. It makes request types only, so there is no issue type. */
const THINGS: { word: string; name: string; icon: IconGlyph }[] = [
  { word: "add_department", name: "department", icon: HierarchyOutline },
  { word: "add_folder", name: "folder", icon: FolderOutline },
  { word: "add_project", name: "project", icon: ProjectsOutline },
  { word: "add_list", name: "list", icon: CheckDoneOutline },
  { word: "add_type", name: "type", icon: RequestOutline },
];

type Props = {
  /** Of the place: the organization, a department or a folder. */
  name: string;
  can: string[];
  /** Absent for the organization. */
  department?: TTreeDepartment;
  folderId?: string;
  /** Opens the place, to see what is added to it. */
  onAdd?: () => void;
};

/** The "+" of a place. */
export function AddMenu({ name, can, department, folderId, onAdd }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const router = useAppRouter();
  const [adding, setAdding] = useState<string | null>(null);
  const closeOnPhone = useCloseOnPhone();
  const close = () => setAdding(null);

  const things = THINGS.filter(({ word }) => can.includes(word));
  if (things.length === 0) return null;

  return (
    <>
      <Menu>
        <MenuTrigger
          render={
            <IconButton
              variant="ghost"
              size="xs"
              icon={<Icon icon={AddOutline} />}
              aria-label={t("od-places:add_to", { name })}
            />
          }
        />
        <MenuContent side="bottom" align="start">
          {things.map((thing) => {
            const text = `od-places:add.${thing.name === "project" && !department ? "shared" : thing.name}`;
            return (
              <MenuItem
                key={thing.word}
                icon={<Icon icon={thing.icon} />}
                label={t(`${text}.label`)}
                description={t(`${text}.about`)}
                onClick={() => {
                  setAdding(thing.name);
                  onAdd?.();
                }}
              />
            );
          })}
        </MenuContent>
      </Menu>

      {adding === "department" && (
        <UnitForm
          kind="departments"
          onClose={close}
          onSave={async (values) => {
            const { id } = await unitService.create("departments", values);
            // It has no people yet, so it is in nobody's sidebar.
            closeOnPhone();
            router.push(`/${workspaceSlug}/settings/departments?open=${id}`);
          }}
        />
      )}
      {(adding === "project" || adding === "list") && (
        <CreateProjectModal
          isOpen
          onClose={close}
          workspaceSlug={workspaceSlug.toString()}
          place={{ kind: adding, department: department?.id ?? null, folder: folderId ?? null }}
        />
      )}
      {adding === "folder" && department && <FolderForm departmentId={department.id} onClose={close} />}
      {adding === "type" && department && (
        <CreateTypeDialog
          departmentId={department.id}
          folderId={folderId}
          onClose={close}
          onCreated={({ id }) => {
            close();
            closeOnPhone();
            router.push(`/${workspaceSlug}/departments/${department.code}/request-types/${id}`);
          }}
        />
      )}
    </>
  );
}
