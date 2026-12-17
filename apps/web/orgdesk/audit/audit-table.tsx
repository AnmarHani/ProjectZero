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
import { openEmergencyDialog } from "@/orgdesk/emergency/emergency-dialog";
import { dateAndTime } from "@/orgdesk/i18n/dates";
import type { TAuditEntry, THiddenEntry, TShownEntry } from "@/orgdesk/services/audit.service";
import { useAccess } from "@/orgdesk/store/use-access";
import { EntryDetail } from "./entry-detail";

const COLUMNS = ["when", "what", "who", "from"] as const;
const isNumber = (text: string) => /-\d+$/.test(text);
const isRequest = ({ place }: TAuditEntry) => place?.kind === "department";

export function AuditTable({ entries }: { entries: TAuditEntry[] | undefined }) {
  const { t } = useTranslation();
  return (
    <Table variant="table">
      <TableHeader>
        <TableRow>
          {COLUMNS.map((name) => (
            <TableHead
              key={name}
              label={t(`od-audit:column.${name}`)}
              pinned="none"
              inset={name === "when" ? "expand" : undefined}
            />
          ))}
          <TableHead label={t("od-audit:column.open")} visuallyHidden pinned="none" />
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
  );
}

function ShownRow({ entry }: { entry: TShownEntry }) {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const [isExpanded, setIsExpanded] = useState(false);
  const { at, sentence, actor, ip, can_open, target_ref } = entry;
  return (
    <>
      <TableRow>
        <TableExpandCell
          pinned="none"
          expanded={isExpanded}
          onExpandedChange={setIsExpanded}
          aria-label={t("od-audit:details", { entry: sentence })}
        >
          {dateAndTime(at)}
        </TableExpandCell>
        <TableCell pinned="none" padding="cell">
          <div className="min-w-64 py-2 break-words whitespace-normal text-primary">{sentence}</div>
        </TableCell>
        <TableCell pinned="none" padding="cell">
          <bdi>{actor?.display_name ?? t("od-audit:system")}</bdi>
        </TableCell>
        <TableCell pinned="none" padding="cell">
          {/* An address of the newer kind is longer than the column. */}
          <div className="min-w-28 break-all whitespace-normal">
            {ip ?? <span className="text-tertiary">{t("common.none")}</span>}
          </div>
        </TableCell>
        <TableCell pinned="none" padding="cell">
          {can_open && isNumber(target_ref) && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("od-audit:open")}
              aria-label={t("od-audit:open_number", { number: target_ref })}
              nativeButton={false}
              // The page for emergency access sends on to Plane's item page whoever can open the item there.
              render={<Link href={`/${workspaceSlug}/${isRequest(entry) ? "browse" : "item-view"}/${target_ref}`} />}
            />
          )}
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
  const about = [place && (place.label ?? t(`od-roles:kind.${place.kind}`)), target_ref].filter(Boolean);
  return (
    <TableRow>
      <TableExpandCell pinned="none">{dateAndTime(at)}</TableExpandCell>
      <TableCell pinned="none" padding="cell">
        <div className="flex min-w-64 flex-col py-2 whitespace-normal">
          <span className="text-primary">{action_label}</span>
          <span className="text-caption-md-regular text-tertiary">
            {about.map((name, index) => (
              <span key={name}>
                {index > 0 && " · "}
                <bdi>{name}</bdi>
              </span>
            ))}
          </span>
        </div>
      </TableCell>
      <TableCell pinned="none" padding="cell" colSpan={2}>
        <span className="text-tertiary">{t("od-audit:hidden")}</span>
      </TableCell>
      <TableCell pinned="none" padding="cell">
        {/* The server opens items of projects this way. Requests follow in M3. */}
        {isNumber(target_ref) && !isRequest(entry) && action !== "work_item.deleted" && can("org.emergency.use") && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("od-audit:open_with_emergency_access")}
            onClick={() => openEmergencyDialog(target_ref)}
          />
        )}
      </TableCell>
    </TableRow>
  );
}
