// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import {
  Table,
  TableBody,
  TableCell,
  TableExpandCell,
  TableHead,
  TableHeader,
  TableRow,
  TableSkeletonBody,
  TableSkeletonCell,
} from "@makeplane/propel/components/table";
import { useTranslation } from "@plane/i18n";
import { openEmergencyDialog } from "@/projectzero/emergency/emergency-dialog";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TAuditEntry, THiddenEntry, TShownEntry } from "@/projectzero/services/audit.service";
import { useAccess } from "@/projectzero/store/use-access";
import { EntryDetail } from "./entry-detail";

const COLUMNS = ["when", "what", "who", "from"] as const;
const timeClass = "inline-block min-w-24 whitespace-normal md:whitespace-nowrap";
const isNumber = (text: string) => /-\d+$/.test(text);
const isRequest = ({ place }: TAuditEntry) => place?.kind === "department";

export function AuditTable({ entries }: { entries: TAuditEntry[] | undefined }) {
  const { t } = useTranslation();
  return (
    // On a phone the two columns share the screen: without a fixed width the longest button would push the text out of it.
    <div className="max-md:[&_table]:table-fixed max-md:[&_td:nth-child(n+3)]:hidden max-md:[&_th:first-child]:w-36 max-md:[&_th:nth-child(n+3)]:hidden">
      <Table variant="table">
        <TableHeader>
          <TableRow>
            {COLUMNS.map((name) => (
              <TableHead
                key={name}
                label={t(`pz-audit:column.${name}`)}
                pinned="none"
                inset={name === "when" ? "expand" : undefined}
              />
            ))}
            <TableHead label={t("pz-audit:column.open")} visuallyHidden pinned="none" />
          </TableRow>
        </TableHeader>
        {entries ? (
          <TableBody>
            {entries.map((entry) =>
              entry.redacted ? <HiddenRow key={entry.id} entry={entry} /> : <ShownRow key={entry.id} entry={entry} />
            )}
          </TableBody>
        ) : (
          <TableSkeletonBody aria-label={t("common.loading")}>
            {[...COLUMNS, "open"].map((name) => (
              <TableSkeletonCell key={name} pinned="none" />
            ))}
          </TableSkeletonBody>
        )}
      </Table>
    </div>
  );
}

function ShownRow({ entry }: { entry: TShownEntry }) {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const [isExpanded, setIsExpanded] = useState(false);
  const { at, sentence, actor, ip, can_open, target_ref } = entry;
  const actorName = actor?.display_name ?? t("pz-audit:system");
  const open = can_open && isNumber(target_ref) && (
    <Button
      variant="secondary"
      size="sm"
      stretch="auto"
      label={t("pz-audit:open")}
      aria-label={t("pz-audit:open_number", { number: target_ref })}
      nativeButton={false}
      render={<Link href={`/${workspaceSlug}/${isRequest(entry) ? "browse" : "item-view"}/${target_ref}`} />}
    />
  );
  return (
    <>
      <TableRow>
        <TableExpandCell
          pinned="none"
          expanded={isExpanded}
          onExpandedChange={setIsExpanded}
          aria-label={t("pz-audit:details", { entry: sentence })}
        >
          <span className={timeClass}>{dateAndTime(at)}</span>
        </TableExpandCell>
        <TableCell pinned="none" padding="cell">
          <div className="space-y-2 py-2">
            {/* It begins with a name, which must not turn an Arabic sentence around. */}
            <p className="wrap-anywhere whitespace-normal text-primary [unicode-bidi:isolate] md:min-w-64">
              {sentence}
            </p>
            <div className="space-y-1 text-caption-md-regular whitespace-normal text-secondary md:hidden">
              <div>
                <bdi>{actorName}</bdi>
              </div>
              {ip && (
                <div className="wrap-anywhere">
                  <bdi dir="ltr">{ip}</bdi>
                </div>
              )}
              {open}
            </div>
          </div>
        </TableCell>
        <TableCell pinned="none" padding="cell">
          <bdi>{actorName}</bdi>
        </TableCell>
        <TableCell pinned="none" padding="cell">
          {/* An address of the newer kind is longer than the column. */}
          <div className="min-w-28 break-all whitespace-normal">
            {ip ? <bdi dir="ltr">{ip}</bdi> : <span className="text-tertiary">{t("common.none")}</span>}
          </div>
        </TableCell>
        <TableCell pinned="none" padding="cell">
          {open}
        </TableCell>
      </TableRow>
      {isExpanded && (
        <TableRow>
          <TableCell pinned="none" padding="cell" colSpan={COLUMNS.length + 1}>
            <div className="ps-3">
              <EntryDetail entry={entry} />
            </div>
          </TableCell>
        </TableRow>
      )}
    </>
  );
}

/** Says no more than the server does: when, what, in which place and the number. */
function HiddenRow({ entry }: { entry: THiddenEntry }) {
  const { at, action, action_label, place, target_ref } = entry;
  const { t } = useTranslation();
  const { can } = useAccess();
  const about = [place && (place.label ?? t(`pz-roles:kind.${place.kind}`)), target_ref].filter(Boolean);
  // What was deleted has nothing left to open.
  const open = isNumber(target_ref) &&
    !["work_item.deleted", "request.purged"].includes(action) &&
    can("org.emergency.use") && (
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        label={t("pz-audit:open_with_emergency_access")}
        onClick={() => openEmergencyDialog(target_ref)}
      />
    );
  return (
    <TableRow>
      <TableExpandCell pinned="none">
        <span className={timeClass}>{dateAndTime(at)}</span>
      </TableExpandCell>
      <TableCell pinned="none" padding="cell">
        <div className="flex flex-col py-2 wrap-anywhere whitespace-normal md:min-w-64">
          <span className="text-primary">{action_label}</span>
          <span className="text-caption-md-regular text-tertiary">
            {about.map((name, index) => (
              <span key={name}>
                {index > 0 && " · "}
                <bdi>{name}</bdi>
              </span>
            ))}
          </span>
          <div className="mt-2 space-y-2 md:hidden">
            <p className="text-tertiary">{t("pz-audit:hidden")}</p>
            {open && (
              <div className="min-w-0 [&_button]:h-auto [&_button]:max-w-full [&_button]:py-1 [&_button]:whitespace-normal">
                {open}
              </div>
            )}
          </div>
        </div>
      </TableCell>
      <TableCell pinned="none" padding="cell" colSpan={2}>
        <span className="text-tertiary">{t("pz-audit:hidden")}</span>
      </TableCell>
      <TableCell pinned="none" padding="cell">
        {open}
      </TableCell>
    </TableRow>
  );
}
