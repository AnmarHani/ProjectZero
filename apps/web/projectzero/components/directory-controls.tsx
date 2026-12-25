// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { InputField } from "@makeplane/propel/components/input-field";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { SearchOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { DirectoryProjectPicker } from "./directory-project-picker";
import { DIRECTORY_TABS, MAX_SEARCH_LENGTH, type TDirectoryQuery, type TDirectoryTab } from "./directory-query";

type Props = { query: TDirectoryQuery; change: (patch: Partial<TDirectoryQuery>) => void };

export function DirectoryControls({
  query,
  change,
  projectIds,
  tabLabel,
  tabName,
  searchLabel,
  children,
}: Props & {
  projectIds?: ReadonlySet<string>;
  tabLabel: string;
  tabName: (tab: TDirectoryTab) => string;
  searchLabel: string;
  children?: ReactNode;
}) {
  return (
    <>
      <div className="shrink-0 overflow-x-auto border-b border-subtle px-page-x">
        <Tabs variant="underline" value={query.tab} onValueChange={(tab: TDirectoryTab) => change({ tab })}>
          <TabsList aria-label={tabLabel}>
            {DIRECTORY_TABS.map((tab) => (
              <Tab key={tab} value={tab} label={tabName(tab)} />
            ))}
          </TabsList>
        </Tabs>
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-subtle px-page-x py-3">
        <div className="w-full min-w-0 sm:w-64">
          <InputField
            type="search"
            dir="auto"
            size="lg"
            orientation="vertical"
            value={query.q}
            maxLength={MAX_SEARCH_LENGTH}
            placeholder={searchLabel}
            aria-label={searchLabel}
            startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
            onChange={(event) => change({ q: event.target.value })}
          />
        </div>
        <div className="min-w-32 flex-1 sm:ms-auto sm:max-w-60">
          <DirectoryProjectPicker
            projectIds={projectIds}
            value={query.project}
            onChange={(project) => change({ project })}
          />
        </div>
        {children}
      </div>
    </>
  );
}

export function DirectoryPagination({
  query,
  change,
  nextPage,
  label,
}: Props & { nextPage: number | null; label: string }) {
  const { t } = useTranslation();
  return (
    <>
      {(query.page > 1 || nextPage !== null) && (
        <nav className="flex flex-wrap items-center justify-center gap-3 py-4" aria-label={label}>
          <Button
            size="md"
            variant="secondary"
            stretch="auto"
            label={t("pz-docs:previous")}
            disabled={query.page === 1}
            onClick={() => change({ page: query.page - 1 })}
          />
          <span className="text-body-xs-regular text-secondary" aria-live="polite">
            {t("pz-docs:page", { page: query.page })}
          </span>
          <Button
            size="md"
            variant="secondary"
            stretch="auto"
            label={t("pz-docs:next")}
            disabled={nextPage === null}
            onClick={() => change({ page: nextPage ?? query.page })}
          />
        </nav>
      )}
    </>
  );
}
