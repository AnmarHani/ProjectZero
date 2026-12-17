// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { ControlLink, ERowVariant, Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn, getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { Chip } from "../chip";
import { OrgdeskStatusChip } from "../status-chip";
import { RequestTypeIcon } from "../type-icon";
import type { TPerson, TRequestRow } from "../types";

const WaitingFor = observer(function WaitingFor({ people }: { people: TPerson[] }) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  if (people.length === 0) return null;
  const [{ id, display_name: name }, ...others] = people;
  return (
    <Chip
      icon={<Avatar size="2xs" src={getFileURL(getUserDetails(id)?.avatar_url ?? "")} alt={name} aria-hidden="true" />}
      label={t("od-requests:with", { name, others: others.length })}
      tooltip={people.map((person) => person.display_name).join(", ")}
    />
  );
});

type Props = { request: TRequestRow; href: string; isOpen: boolean; onOpen: () => void };

/** Looks like a work item in Plane's list. The whole row opens the request. */
export function OrgdeskRequestRow({ request: { name, od }, href, isOpen, onOpen }: Props) {
  return (
    <Row
      data-request-row
      variant={ERowVariant.HUGGING}
      className={cn(
        "border-b border-subtle bg-layer-transparent transition-colors last:border-b-transparent hover:bg-layer-transparent-hover",
        { "bg-layer-transparent-hover": isOpen }
      )}
    >
      <ControlLink
        href={href}
        onClick={onOpen}
        className="flex min-h-11 items-center gap-x-3 gap-y-1.5 px-page-x py-2 outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset max-md:flex-wrap"
      >
        <bdi className="min-w-14 shrink-0 text-caption-md-medium text-tertiary">{od.number}</bdi>
        <bdi className="min-w-0 flex-1 truncate text-body-xs-medium text-primary md:min-w-60">{name}</bdi>
        <span className="flex min-w-0 items-center gap-2 max-md:w-full max-md:flex-wrap">
          <OrgdeskStatusChip status={od.status} />
          <WaitingFor people={od.waiting_for} />
          <Chip icon={<RequestTypeIcon type={od.type} size={14} />} label={od.type.label} />
        </span>
      </ControlLink>
    </Row>
  );
}
