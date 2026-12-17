// SPDX-License-Identifier: AGPL-3.0-only

import { PriorityIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { Chip } from "../chip";
import { PersonChip, RequestRowFrame } from "../list/request-row";
import { OrgdeskStatusChip } from "../status-chip";
import type { TResolveRow } from "../types";
import { TakeButton } from "./take-action";

type Props = { row: TResolveRow; href: string; isOpen: boolean; onOpen: () => void };

/** A request that the person resolves, or may take. */
export function ResolveRow({ row: { id, name, od, ...row }, ...frame }: Props) {
  const { t } = useTranslation();
  const priority = row.priority ?? "none";
  return (
    <RequestRowFrame
      number={od.number}
      name={name}
      actions={od.can_take && <TakeButton id={id} number={od.number} />}
      {...frame}
    >
      <OrgdeskStatusChip status={od.status} />
      {od.requester && (
        <PersonChip
          person={od.requester}
          label={od.requester.display_name}
          tooltip={`${t("od-requests:requester")}: ${od.requester.display_name}`}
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
