// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { uniqBy } from "lodash-es";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@makeplane/propel/components/table";
import { useTranslation } from "@plane/i18n";
import { textOf } from "@/projectzero/access/permissions";
import type { TAuditValue, TShownEntry } from "@/projectzero/services/audit.service";

const fact = (label: string, value: ReactNode) =>
  value && (
    <div className="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-4">
      <dt className="text-tertiary">{label}</dt>
      <dd className="min-w-0 text-primary">{value}</dd>
    </div>
  );

/** What was changed from what to what, and why. */
export function EntryDetail({ entry }: { entry: TShownEntry }) {
  const { t } = useTranslation();
  const { action_label, place, target_ref, reason, before, after, ai_assisted } = entry;

  const shown = ({ key, value }: TAuditValue) => {
    if (value === null || value.length === 0) return <span className="text-tertiary">{t("common.none")}</span>;
    const lines = [value].flat().map((one) => (key === "permissions" ? t(textOf(one)) : one));
    return <bdi className="whitespace-pre-line">{lines.join("\n")}</bdi>;
  };
  const sides = [
    { name: t("pz-audit:before"), values: before },
    { name: t("pz-audit:after"), values: after },
  ].filter(({ values }) => values?.length);
  const changed = uniqBy(
    sides.flatMap(({ values }) => values ?? []),
    "key"
  );

  return (
    <div className="flex max-w-2xl flex-col gap-4 py-2 text-body-xs-regular whitespace-normal">
      <dl className="flex flex-col gap-2 px-3">
        {fact(t("pz-audit:filter.action"), action_label)}
        {fact(t("pz-audit:filter.place"), place?.label && <bdi>{place.label}</bdi>)}
        {fact(t("pz-audit:number"), target_ref && <bdi>{target_ref}</bdi>)}
        {fact(t("pz-audit:reason"), reason && <bdi className="whitespace-pre-line">{reason}</bdi>)}
        {fact(t("pz-audit:ai"), ai_assisted && t("yes"))}
      </dl>
      {changed.length > 0 && (
        // The row around it is lighter than a page in the dark.
        <div className="[--table-surface:transparent]">
          <Table variant="plain">
            <TableHeader>
              <TableRow>
                <TableHead pinned="none" label={t("pz-audit:changed")} />
                {sides.map(({ name }) => (
                  <TableHead key={name} pinned="none" label={name} />
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {changed.map(({ key, label }) => (
                <TableRow key={key}>
                  <TableCell pinned="none" padding="cell">
                    <div className="whitespace-normal">{label}</div>
                  </TableCell>
                  {sides.map(({ name, values }) => {
                    const value = values?.find((each) => each.key === key);
                    return (
                      <TableCell key={name} pinned="none" padding="cell">
                        <div className="py-2 break-words whitespace-normal text-primary">{value && shown(value)}</div>
                      </TableCell>
                    );
                  })}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}
