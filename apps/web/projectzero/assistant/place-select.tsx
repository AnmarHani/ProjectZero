// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";

/** Stands for the person's own list among the projects. */
const PERSONAL = "personal";

type Props = {
  /** A project, `null` for personal tasks, `undefined` when the tasks of a plan go to different places. */
  value: string | null | undefined;
  onChange: (project: string | null) => void;
  variant: "select-lg" | "pill-md";
  disabled?: boolean;
  id?: string;
};

/** Where new tasks go: "Personal tasks" first, then the projects where the person may add work items. */
export const PlaceSelect = observer(function PlaceSelect({ value, onChange, variant, disabled, id }: Props) {
  const { t } = useTranslation();
  const { joinedProjectIds, getProjectById } = useProject();
  const { projectsWithCreatePermissions } = useUser();
  const projects = joinedProjectIds.filter(
    (projectId) => projectId in (projectsWithCreatePermissions ?? {}) && !getProjectById(projectId)?.archived_at
  );
  return (
    <Select<string>
      value={value === undefined ? null : (value ?? PERSONAL)}
      getValues={() => [PERSONAL, ...projects]}
      getOptionValue={(place) => place}
      getOptionLabel={(place) =>
        place === PERSONAL ? t("pz-assistant:window.personal") : (getProjectById(place)?.name ?? "")
      }
      onChange={(place) => place && onChange(place === PERSONAL ? null : place)}
      placeholder={t("pz-assistant:window.several_places")}
      pinSelected={false}
      disabled={disabled}
    >
      <Select.Trigger variant={variant} id={id} className={variant === "select-lg" ? "w-full" : ""}>
        <Select.Value />
      </Select.Trigger>
    </Select>
  );
});
