// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { PlaceAccess } from "@/projectzero/access/place-access";
import { DepartmentRateSection } from "@/projectzero/budget/department-rate";
import { NotFound } from "@/projectzero/components/not-found";
import { useReloadTree } from "@/projectzero/places/use-tree";
import { unitService } from "@/projectzero/services/unit.service";
import type { TDepartmentSettings } from "@/projectzero/services/unit.service";
import { LabelsTab } from "@/projectzero/departments/settings/labels-tab";
import { PurgeSection } from "@/projectzero/departments/settings/purge-section";
import { DepartmentStatusesTab } from "@/projectzero/departments/settings/statuses-tab";
import { WorkingDaysSection } from "@/projectzero/settings/working-days-section";
import { useAccess } from "@/projectzero/store/use-access";
import { DepartmentFolders } from "./department-folders";
import { departmentTabs, type TTab } from "./department-tabs";
import { UnitForm } from "./unit-form";
import { UnitMemberList } from "./unit-member-list";

type Props = { department: TDepartmentSettings; onChanged: () => void };

export function DepartmentSettings({ department, onChanged }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug, tab: selected } = useParams();
  const router = useRouter();
  const { can, isLoading } = useAccess();
  const place = { department: department.id };
  const manager = can("dept.settings.manage", place);
  const tabs = departmentTabs(department.can, manager, can("dept.structure.manage", place));
  const tab = selected ?? tabs[0];
  if (isLoading) return null;
  if (!tabs.some((key) => key === tab)) return <NotFound />;
  const labels = {
    general: t("pz-units:settings.tabs.general"),
    folders: t("pz-units:settings.tabs.folders"),
    "working-days": t("pz-working-days:title"),
    statuses: t("pz-settings:pages.statuses"),
    labels: t("pz-settings:pages.labels"),
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-h4-medium break-words text-primary">
          <bdi>{department.name.label}</bdi>
        </h1>
        <p className="text-body-xs-regular text-tertiary">
          {department.code}
          {" · "}
          {t("pz-units:settings.members", { count: department.member_count })}
        </p>
      </div>
      {(manager || tabs.length > 1) && (
        <div className="flex flex-wrap items-start gap-x-4 gap-y-2">
          {tabs.length > 1 && (
            <div className="max-w-full overflow-x-auto">
              <Tabs
                variant="underline"
                value={tab}
                onValueChange={(next: TTab) =>
                  router.push(`/${workspaceSlug}/settings/departments/${department.id}/${next}`)
                }
              >
                <TabsList aria-label={t("pz-units:settings.title")}>
                  {tabs.map((each) => (
                    <Tab key={each} value={each} label={labels[each]} />
                  ))}
                </TabsList>
              </Tabs>
            </div>
          )}
          {manager && (
            <Link
              className="rounded-sm py-1 text-body-xs-medium text-accent-primary hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
              href={`/${workspaceSlug}/automations/?department=${department.id}`}
            >
              {t("pz-automation:title")}
            </Link>
          )}
        </div>
      )}
      {tab === "general" && <General department={department} onChanged={onChanged} hasRate={manager} />}
      {tab === "folders" && <DepartmentFolders department={department} onChanged={onChanged} />}
      {tab === "working-days" && <WorkingDaysSection key={department.id} department={department.id} />}
      {tab === "statuses" && <DepartmentStatusesTab department={department.id} />}
      {tab === "labels" && <LabelsTab departmentId={department.id} />}
    </div>
  );
}

function General({ department, onChanged, hasRate }: Props & { hasRate: boolean }) {
  const { t } = useTranslation();
  const reloadTree = useReloadTree();
  const [isRenaming, setIsRenaming] = useState(false);
  const { can } = department;

  return (
    <div className="flex flex-col gap-8">
      <SettingsHeading
        variant="h6"
        title={t("pz-units:settings.names")}
        description={
          <span className="flex flex-col gap-0.5">
            {department.name.en && <bdi dir="ltr">{department.name.en}</bdi>}
            {department.name.ar && <bdi dir="rtl">{department.name.ar}</bdi>}
          </span>
        }
        control={
          can.includes("rename") && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-units:rename")}
              onClick={() => setIsRenaming(true)}
            />
          )
        }
      />
      {hasRate && <DepartmentRateSection department={department.id} />}
      {can.includes("members") && (
        <UnitMemberList
          kind="departments"
          unitId={department.id}
          heading={
            <SettingsHeading variant="h6" title={t("members")} description={t("pz-units:settings.members_about")} />
          }
          onChanged={onChanged}
        />
      )}
      {can.includes("roles") && (
        <section className="flex flex-col gap-2" aria-label={t("pz-access:grants.roles")}>
          <PlaceAccess
            place={{ kind: "department", id: department.id, label: department.name.label }}
            heading={<SettingsHeading variant="h6" title={t("pz-access:grants.roles")} />}
          />
        </section>
      )}
      {/* The managers of the department and the org admins, as on the server. */}
      {can.includes("roles") && <PurgeSection department={department.id} />}
      {isRenaming && (
        <UnitForm
          kind="departments"
          unit={department}
          onClose={() => setIsRenaming(false)}
          onSave={async (values) => {
            await unitService.rename("departments", department.id, values.name);
            onChanged();
            void reloadTree();
          }}
        />
      )}
    </div>
  );
}
