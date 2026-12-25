// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { LockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useAccess } from "@/projectzero/store/use-access";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { TransferOwnership } from "./transfer-dialog";

export function OwnerBadge() {
  const { t } = useTranslation();
  return (
    <span role="img" aria-label={t("pz-owner:locked")} className="inline-flex">
      <Badge variant="brand" size="sm" startIcon={<Icon icon={LockOutline} />} label={t("pz-owner:owner")} />
    </span>
  );
}

/** The owner and admin grants live at the organization level, never on a project or department. */
export function OrganizationRoles() {
  const { t } = useTranslation();
  const { can } = useAccess();
  const { peopleAndRoles } = useProjectZero();
  const { currentWorkspace } = useWorkspace();
  if (!can("org.access.manage")) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-subtle pb-4">
      <div className="flex min-w-0 flex-1 basis-72 flex-col gap-1 text-body-xs-regular text-secondary">
        <p>{t("pz-owner:about")}</p>
        <p>{t("pz-owner:privacy")}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-people-and-roles:menu")}
          onClick={() => peopleAndRoles.open({ kind: "organization", label: currentWorkspace?.name })}
        />
        <TransferOwnership />
      </div>
    </div>
  );
}
