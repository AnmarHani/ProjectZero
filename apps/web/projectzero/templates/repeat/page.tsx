// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useSearchParams } from "react-router";
import { InputField } from "@makeplane/propel/components/input-field";
import { Icon } from "@makeplane/propel/components/icon";
import { AutomationsOutline, RepeatOutline, SearchOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useProject } from "@/hooks/store/use-project";
import { useManagesRules } from "@/projectzero/automations/navigation";
import { AutomationTabs } from "@/projectzero/automations/tabs";
import { useAccess } from "@/projectzero/store/use-access";
import { ScheduleList } from "./repeating-work";

/** Everything that is created again and again: a person's own, or all of a project that they manage. */
export const RepeatingWork = observer(function RepeatingWork({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const managesRules = useManagesRules();
  const { workspaceProjectIds, getProjectById } = useProject();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");

  const mine = { id: "", name: t("pz-templates:repeat.mine") };
  const places = [
    mine,
    ...(workspaceProjectIds ?? [])
      .filter((id) => can("project.manage", { project: id }))
      .map((id) => ({ id, name: getProjectById(id)?.name ?? "" })),
  ];
  const place = places.find(({ id }) => id === params.get("project")) ?? mine;
  const title = t("pz-templates:repeat.section_title");
  return (
    <>
      <PageHead title={title} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                {managesRules && (
                  <Breadcrumbs.Item
                    component={
                      <BreadcrumbLink
                        href={`/${workspaceSlug}/automations/`}
                        label={t("pz-automation:title")}
                        icon={<AutomationsOutline className="size-4 text-tertiary" />}
                      />
                    }
                  />
                )}
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink label={title} icon={<RepeatOutline className="size-4 text-tertiary" />} isLast />
                  }
                  isLast
                />
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <ContentWrapper>
        <div className="mx-auto flex max-w-6xl flex-col gap-5 px-page-x py-5">
          <AutomationTabs workspaceSlug={workspaceSlug} current="repeating" />
          <h1 className="sr-only">{title}</h1>
          <p className="text-body-sm-regular text-secondary">{t("pz-templates:repeat.section_about")}</p>
          <div className="flex flex-wrap items-center gap-3">
            <div className="min-w-56 flex-1">
              <InputField
                type="search"
                dir="auto"
                size="lg"
                orientation="vertical"
                value={search}
                placeholder={t("pz-templates:repeat.search")}
                aria-label={t("pz-templates:repeat.search")}
                startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
                onChange={(event) => setSearch(event.target.value)}
              />
            </div>
            {places.length > 1 && (
              <div className="w-full sm:w-64">
                <Select<(typeof places)[number]>
                  value={place}
                  getValues={() => places}
                  getOptionLabel={({ name }) => name}
                  getOptionValue={({ id }) => id}
                  onChange={(id) => setParams(id ? { project: id } : {})}
                  placeholder={t("pz-templates:repeat.project")}
                  pinSelected={false}
                >
                  <Select.Trigger variant="select-md" className="w-full min-w-0">
                    <Select.Value />
                  </Select.Trigger>
                </Select>
              </div>
            )}
          </div>
          <ScheduleList
            key={place.id}
            projectId={place.id || undefined}
            query={search}
            emptyText={t(
              search
                ? "pz-templates:none_found"
                : place.id
                  ? "pz-templates:repeat.none_in_project"
                  : "pz-templates:repeat.none_mine"
            )}
          />
        </div>
      </ContentWrapper>
    </>
  );
});
