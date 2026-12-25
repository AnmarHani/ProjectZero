// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import { draggable } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { omit } from "lodash-es";
import { PriorityIcon } from "@plane/blocks/icons";
import { ControlLink } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { Board, BoardColumn } from "@/projectzero/components/board";
import { Chip } from "@/projectzero/components/requests/chip";
import { useRequestCommand } from "@/projectzero/components/requests/detail/use-request";
import { PersonChip } from "@/projectzero/components/requests/list/request-row";
import { TakeButton } from "@/projectzero/components/requests/resolve/take-action";
import { ProjectZeroStatusChip, RequestStatusIcon } from "@/projectzero/components/requests/status-chip";
import { RequestTypeIcon } from "@/projectzero/components/requests/type-icon";
import { resolveService } from "@/projectzero/services/resolve.service";
import { canMove, columnsOf } from "./groups";
import type { TRow, TStatus } from "./groups";
import { RequestTarget, Step } from "./row";

const KIND = "DEPARTMENT_REQUEST";

export type TLink = { href: string; isOpen: boolean; onOpen: () => void };
export type TColumn = { key: string; name: string; rows: TRow[]; status?: TStatus };

/** Looks like a work item on Plane's board. Whoever may change its status drags it to another one. */
function RequestCard({ row, href, isOpen, onOpen, isByStatus }: TLink & { row: TRow; isByStatus: boolean }) {
  const { t } = useTranslation();
  const link = useRef<HTMLAnchorElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const { id, ref, name, type, status, step, requester, team, assignees, priority, can } = row;
  const isMovable = can.includes("status");

  useEffect(() => {
    if (!link.current || !isMovable) return;
    return draggable({
      element: link.current,
      getInitialData: () => ({ type: KIND, id }),
      onDragStart: () => setIsDragging(true),
      onDrop: () => setIsDragging(false),
    });
  }, [id, isMovable]);

  return (
    <div
      data-request-row={ref}
      className={cn(
        "rounded-lg border border-subtle-1 bg-layer-2 text-body-xs-regular transition-all hover:border-strong hover:shadow-raised-200",
        { "border-accent-strong hover:border-accent-strong": isOpen, "opacity-50": isDragging }
      )}
    >
      <ControlLink
        ref={link}
        href={href}
        onClick={onOpen}
        className="flex flex-col gap-2 rounded-lg p-3 outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
      >
        <span className="flex min-w-0 items-center gap-2 text-tertiary">
          <bdi dir="ltr" className="shrink-0 text-caption-md-medium tabular-nums">
            {ref}
          </bdi>
          <RequestTypeIcon type={{ ...type, icon: type.logo_props }} size={14} />
          <bdi className="truncate">{type.label}</bdi>
        </span>
        <bdi className="text-body-sm-medium break-words text-primary">{name}</bdi>
        {step && <Step step={step} />}
        <span className="flex flex-wrap items-center gap-2">
          {!isByStatus && <ProjectZeroStatusChip status={{ ...status, phrase: status.label }} />}
          {priority && priority !== "none" && (
            <Chip icon={<PriorityIcon priority={priority} />} label={t(priority)} isWhole />
          )}
          {requester && (
            <PersonChip
              person={requester}
              label={requester.display_name}
              tooltip={`${t("pz-requests:requester")} · ${requester.display_name}`}
            />
          )}
          {team && <Chip label={team.label} />}
          {assignees.map((person) => (
            <PersonChip key={person.id} person={person} label={person.display_name} />
          ))}
          <RequestTarget step={step} target={row.target} />
        </span>
      </ControlLink>
      {can.includes("take") && (
        <div className="px-3 pb-3 max-md:[--control-height-sm:2.75rem]">
          <TakeButton id={id} number={ref} />
        </div>
      )}
    </div>
  );
}

type Props = {
  rows: TRow[];
  statuses: TStatus[];
  /** Columns of another grouping than by status. Cards move only between statuses. */
  groups?: TColumn[];
  linkOf: (row: TRow) => TLink;
};

/** Plane's board of the requests. By status, the columns are the department's own statuses. */
export function RequestBoard({ rows, statuses, groups, linkOf }: Props) {
  const [moved, setMoved] = useState<Record<string, TStatus>>({});
  const command = useRequestCommand(() => document.querySelector<HTMLElement>("[data-request-list]"));
  const shown = rows.map((row) => (moved[row.id] ? { ...row, status: moved[row.id] } : row));
  const columns =
    groups ??
    columnsOf(shown, statuses).map(({ status, rows: held }) => ({
      key: status.id,
      name: status.label,
      rows: held,
      status,
    }));

  // The card stands in its new column while the server is asked. Afterwards the list shows what is true.
  const move = async (row: TRow, to: TStatus) => {
    setMoved((now) => ({ ...now, [row.id]: to }));
    await command(() => resolveService.setStatus(row.id, to.standard, to.id));
    setMoved((now) => omit(now, row.id));
  };
  const target = (id: string, to?: TStatus) => {
    const row = shown.find((one) => one.id === id);
    return to && row && canMove(row, to) ? row : undefined;
  };

  return (
    <Board>
      {columns.map(({ key, name, rows: held, status }) => (
        <BoardColumn
          key={key}
          kind={KIND}
          label={name}
          header={
            <>
              {status && <RequestStatusIcon status={status.standard} className="size-4" />}
              <bdi className="min-w-0 truncate text-body-sm-medium text-primary">{name}</bdi>
              <span className="text-body-xs-medium text-tertiary tabular-nums">{held.length}</span>
            </>
          }
          canDrop={(id) => !!target(id, status)}
          onDrop={(id) => {
            const row = target(id, status);
            if (row && status) void move(row, status);
          }}
        >
          {held.map((row) => (
            <RequestCard key={row.id} row={row} isByStatus={!!status} {...linkOf(row)} />
          ))}
        </BoardColumn>
      ))}
    </Board>
  );
}
