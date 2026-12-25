// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { useAppRouter } from "@/hooks/use-app-router";
import { DepartmentPage } from "@/projectzero/components/departments/page";
import { CreateTypeDialog } from "@/projectzero/components/request-types/create-dialog";
import { RequestTypesList } from "@/projectzero/components/request-types/list";
import type { Route } from "./+types/page";

export default function RequestTypesPage({ params: { workspaceSlug, code } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const [isCreating, setIsCreating] = useState(false);
  const hrefOf = (typeId: string) => `/${workspaceSlug}/departments/${code}/request-types/${typeId}`;
  const title = t("pz-request-types:title");

  return (
    <DepartmentPage
      code={code}
      path={[{ label: title }]}
      actions={() => (
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-request-types:new")}
          onClick={() => setIsCreating(true)}
        />
      )}
    >
      {(department) => (
        <div className="p-page-x">
          <PageHead title={`${department.name.label} - ${title}`} />
          <RequestTypesList
            departmentId={department.id}
            hrefOf={hrefOf}
            onNew={() => setIsCreating(true)}
            onCopied={({ id }) => router.push(hrefOf(id))}
          />
          {isCreating && (
            <CreateTypeDialog
              departmentId={department.id}
              onClose={() => setIsCreating(false)}
              onCreated={({ id }) => router.push(hrefOf(id))}
            />
          )}
        </div>
      )}
    </DepartmentPage>
  );
}
