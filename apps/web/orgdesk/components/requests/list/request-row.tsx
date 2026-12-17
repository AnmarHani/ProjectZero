// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { ControlLink, ERowVariant, Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn, getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { Chip } from "../chip";
import { IsItFixedInRow } from "../resolve/is-it-fixed";
import { OrgdeskMiniRoute } from "../route/mini-route";
import { OrgdeskStatusChip } from "../status-chip";
import { RequestTypeIcon } from "../type-icon";
import type { TPerson, TRequestRow } from "../types";

type TPersonChip = { person: TPerson; label: string; tooltip?: string };

/** A chip with the picture of a person. */
export const PersonChip = observer(function PersonChip({ person, label, tooltip }: TPersonChip) {
  const { getUserDetails } = useMember();
  const src = getFileURL(getUserDetails(person.id)?.avatar_url ?? "");
  return (
    <Chip
      icon={<Avatar size="2xs" src={src} alt={person.display_name} aria-hidden="true" />}
      label={label}
      tooltip={tooltip}
    />
  );
});

type TRowFrame = {
  number: string;
  name: string;
  href: string;
  isOpen: boolean;
  onOpen: () => void;
  /** The chips at the end. */
  children: ReactNode;
  /** Buttons of the row. They stand beside the link and not in it. */
  actions?: ReactNode;
};

/** Looks like a work item in Plane's list. The whole row opens the request. */
export function RequestRowFrame({ number, name, href, isOpen, onOpen, children, actions }: TRowFrame) {
  return (
    <Row
      data-request-row={number}
      variant={ERowVariant.HUGGING}
      className={cn(
        "flex flex-wrap items-center border-b border-subtle bg-layer-transparent transition-colors last:border-b-transparent hover:bg-layer-transparent-hover",
        { "bg-layer-transparent-hover": isOpen }
      )}
    >
      <ControlLink
        href={href}
        onClick={onOpen}
        className={cn(
          "flex min-h-11 min-w-0 flex-1 basis-60 items-center gap-x-3 gap-y-1.5 px-page-x py-2 outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset max-md:flex-wrap",
          { "pe-2": actions }
        )}
      >
        <bdi className="min-w-14 shrink-0 text-caption-md-medium text-tertiary tabular-nums">{number}</bdi>
        <bdi className="min-w-0 flex-1 truncate text-body-xs-medium text-primary md:min-w-60">{name}</bdi>
        <span className="flex min-w-0 items-center gap-2 max-md:w-full max-md:flex-wrap">{children}</span>
      </ControlLink>
      {actions && <div className="shrink-0 pe-page-x max-md:[--control-height-sm:2.75rem]">{actions}</div>}
    </Row>
  );
}

type Props = { request: TRequestRow; href: string; isOpen: boolean; onOpen: () => void };

export function OrgdeskRequestRow({ request: { id, name, od }, ...row }: Props) {
  const { t } = useTranslation();
  const [first, ...others] = od.waiting_for;
  const isMyTurn = od.group === "needs_you";
  return (
    <RequestRowFrame
      number={od.number}
      name={name}
      actions={isMyTurn && od.status.standard === "resolved" && <IsItFixedInRow id={id} number={od.number} />}
      {...row}
    >
      {od.step && <OrgdeskMiniRoute step={od.step} />}
      <OrgdeskStatusChip status={od.status} />
      {first && !isMyTurn && (
        <PersonChip
          person={first}
          label={t("od-requests:with", { name: first.display_name, others: others.length })}
          tooltip={od.waiting_for.map((person) => person.display_name).join(", ")}
        />
      )}
      <Chip icon={<RequestTypeIcon type={od.type} size={14} />} label={od.type.label} />
    </RequestRowFrame>
  );
}
