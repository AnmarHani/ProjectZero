// SPDX-License-Identifier: AGPL-3.0-only

import { PriorityIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { Chip } from "../chip";
import { PersonChip, RequestRowFrame } from "../list/request-row";
import { ProjectZeroStatusChip } from "../status-chip";
import type { TResolveRow } from "../types";
import { TakeButton } from "./take-action";

type Props = { row: TResolveRow; href: string; isOpen: boolean; onOpen: () => void };

/** A request that the person resolves, or may take. */
export function ResolveRow({ row: { id, name, pz, ...row }, ...frame }: Props) {
  const { t } = useTranslation();
  const priority = row.priority ?? "none";
  return (
    <RequestRowFrame
      number={pz.number}
      name={name}
      actions={pz.can_take && <TakeButton id={id} number={pz.number} />}
      {...frame}
    >
      <ProjectZeroStatusChip status={pz.status} />
      {pz.team && <Chip label={pz.team.label} />}
      {pz.assignees?.map((person) => (
        <PersonChip key={person.id} person={person} label={person.display_name} tooltip={t("pz-requests:resolver")} />
      ))}
      {pz.requester && (
        <PersonChip
          person={pz.requester}
          label={pz.requester.display_name}
          tooltip={`${t("pz-requests:requester")}: ${pz.requester.display_name}`}
        />
      )}
      <Chip
        icon={<PriorityIcon priority={priority} />}
        label={t(priority)}
        tooltip={`${t("common.priority")}: ${t(priority)}`}
      />
    </RequestRowFrame>
  );
}
