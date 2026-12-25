// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { uniqBy } from "lodash-es";
import useSWRInfinite from "swr/infinite";
import { Button } from "@makeplane/propel/components/button";
import { ExpandableSearch } from "@makeplane/propel/components/expandable-search";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { SettingsHeading } from "@/components/settings/heading";
import useDebounce from "@/hooks/use-debounce";
import { AuditFilters } from "@/projectzero/audit/audit-filters";
import { AuditTable } from "@/projectzero/audit/audit-table";
import { EmergencyDialog } from "@/projectzero/emergency/emergency-dialog";
import { auditService } from "@/projectzero/services/audit.service";
import type { TAuditFilters, TAuditPage } from "@/projectzero/services/audit.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";
import { useAccess } from "@/projectzero/store/use-access";

const isAddress = (text: string) =>
  text.includes(":")
    ? URL.canParse(`http://[${text}]`)
    : /^\d+(\.\d+){3}$/.test(text) && URL.canParse(`http://${text}`);

/** Who changed what in the organization. Nothing here can be changed or deleted. */
export default function AuditLogPage() {
  const { t } = useTranslation();
  const { me } = useAccess();
  const [chosen, setChosen] = useState<TAuditFilters>({});
  const [typed, setTyped] = useState("");
  const [isExporting, setIsExporting] = useState(false);
  const searched = useDebounce(typed.trim(), 400);

  const filters: TAuditFilters = { ...chosen, ...(searched && { [isAddress(searched) ? "ip" : "target"]: searched }) };
  const isFiltered = Object.values(filters).some(Boolean);

  const { data, error, mutate, size, setSize, isValidating } = useSWRInfinite<TAuditPage, TPzError>(
    (index: number, previous: TAuditPage | null) =>
      me && (index === 0 || previous?.next_page_results)
        ? ["pz-audit", me.id, filters, index === 0 ? undefined : previous?.next_cursor]
        : null,
    ([, , asked, cursor]: [string, string, TAuditFilters, string | undefined]) => auditService.list(asked, cursor)
  );
  // An entry written in the meantime moves the last one of a page onto the next page as well.
  const entries =
    data &&
    uniqBy(
      data.flatMap(({ results }) => results),
      "id"
    );
  const hasMore = data?.at(-1)?.next_page_results;

  const download = async () => {
    setIsExporting(true);
    try {
      // The browser takes the mark away that tells Excel which alphabet the file is written in.
      const file = new Blob(["﻿", await auditService.export(filters)], { type: "text/csv" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(file);
      link.download = "audit-log.csv";
      link.click();
      URL.revokeObjectURL(link.href);
      void mutate();
    } catch (refusal) {
      const message = (refusal as TPzError).message || t("pz-common:try_again");
      setToast({ type: "error", title: t("pz-audit:not_exported"), message });
    }
    setIsExporting(false);
  };

  const body = () => {
    if (!entries && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-audit:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (entries?.length === 0)
      return (
        <EmptyStateCompact
          assetKey={isFiltered ? "search-compact" : "activity"}
          title={t(isFiltered ? "pz-audit:no_match" : "pz-audit:empty")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return <AuditTable entries={entries} />;
  };

  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="audit-log" />} hugging>
      <PageHead title={t(WORKSPACE_SETTINGS["audit-log"].i18n_label)} />
      <div className="flex flex-col gap-4">
        <SettingsHeading
          title={t(WORKSPACE_SETTINGS["audit-log"].i18n_label)}
          description={t("pz-audit:about")}
          control={
            <div className="flex flex-wrap items-center gap-3 md:shrink-0 md:flex-nowrap">
              <ExpandableSearch
                size="md"
                aria-label={t("pz-audit:search")}
                clearLabel={t("common.clear")}
                placeholder={t("pz-audit:search")}
                value={typed}
                onValueChange={setTyped}
              />
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("export")}
                loading={isExporting}
                onClick={() => void download()}
              />
            </div>
          }
        />
        <AuditFilters onChange={setChosen} />
        {(filters.actor || filters.ip) && (
          <p className="text-body-xs-regular text-tertiary">{t("pz-audit:hidden_left_out")}</p>
        )}
        {body()}
        {hasMore && (
          <div className="self-center">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("common.load_more")}
              loading={isValidating}
              onClick={() => void setSize(size + 1)}
            />
          </div>
        )}
      </div>
      <EmergencyDialog />
    </SettingsContentWrapper>
  );
}
