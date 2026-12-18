// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { PlaceAccess } from "@/orgdesk/access/place-access";
import { useReloadTree } from "@/orgdesk/places/use-tree";
import { unitService } from "@/orgdesk/services/unit.service";
import type { TDepartmentSettings } from "@/orgdesk/services/unit.service";
import { DepartmentFolders } from "./department-folders";
import { UnitForm } from "./unit-form";
import { UnitMemberList } from "./unit-member-list";

/**
 * The tabs of a department's settings, in the order of design-ui.md 5.4. TK-427 builds the page with General and
 * Folders. Statuses, Labels, Work item types, Custom fields and Automations join here as their tickets are built.
 */
type TTab = "general" | "folders";

type Props = { department: TDepartmentSettings; onChanged: () => void };

/** One department's settings (TK-427): its names and people under General, its folders under Folders. Each part shows
 * only to who may change it, as the server's `can` says. */
export function DepartmentSettings({ department, onChanged }: Props) {
  const { t } = useTranslation();
  const tabs: TTab[] = department.can.includes("folders") ? ["general", "folders"] : ["general"];
  const [tab, setTab] = useState<TTab>("general");

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-h4-medium break-words text-primary">
          <bdi>{department.name.label}</bdi>
        </h1>
        <p className="text-body-xs-regular text-tertiary">
          {department.code}
          {" · "}
          {t("od-units:settings.members", { count: department.member_count })}
        </p>
      </div>
      {tabs.length > 1 && (
        <Tabs variant="underline" value={tab} onValueChange={(next: TTab) => setTab(next)}>
          <TabsList aria-label={t("od-units:settings.title")}>
            {tabs.map((each) => (
              <Tab key={each} value={each} label={t(`od-units:settings.tabs.${each}`)} />
            ))}
          </TabsList>
        </Tabs>
      )}
      {tab === "general" ? (
        <General department={department} onChanged={onChanged} />
      ) : (
        <DepartmentFolders department={department} onChanged={onChanged} />
      )}
    </div>
  );
}

function General({ department, onChanged }: Props) {
  const { t } = useTranslation();
  const reloadTree = useReloadTree();
  const [isRenaming, setIsRenaming] = useState(false);
  const { can } = department;

  return (
    <div className="flex flex-col gap-8">
      <SettingsHeading
        variant="h6"
        title={t("od-units:settings.names")}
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
              label={t("od-units:rename")}
              onClick={() => setIsRenaming(true)}
            />
          )
        }
      />
      {can.includes("members") && (
        <UnitMemberList
          kind="departments"
          unitId={department.id}
          heading={
            <SettingsHeading variant="h6" title={t("members")} description={t("od-units:settings.members_about")} />
          }
          onChanged={onChanged}
        />
      )}
      {can.includes("roles") && (
        <section className="flex flex-col gap-2" aria-label={t("od-access:grants.roles")}>
          <PlaceAccess
            place={{ kind: "department", id: department.id, label: department.name.label }}
            heading={<SettingsHeading variant="h6" title={t("od-access:grants.roles")} />}
          />
        </section>
      )}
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
