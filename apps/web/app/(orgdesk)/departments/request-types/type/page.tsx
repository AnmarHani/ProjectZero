// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";
import { DepartmentPage } from "@/orgdesk/components/departments/page";
import { NotFound } from "@/orgdesk/components/not-found";
import { StateChip } from "@/orgdesk/components/request-types/state-chip";
import { requestTypeService } from "@/orgdesk/services/request-type.service";
import type { Route } from "./+types/page";

/** Holds the place of the form builder (TK-105). */
export default function RequestTypePage({ params: { workspaceSlug, code, typeId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { data: type, error } = useSWR(["od-request-type", currentUser?.id, typeId], () =>
    requestTypeService.load(typeId)
  );

  if (error && !type) return <NotFound />;
  return (
    <DepartmentPage
      code={code}
      path={[
        { label: t("od-request-types:title"), href: `/${workspaceSlug}/departments/${code}/request-types` },
        { label: type?.name.label ?? "" },
      ]}
    >
      {() =>
        type && (
          <div className="p-page-x">
            <PageHead title={type.name.label} />
            <StateChip type={type} />
          </div>
        )
      }
    </DepartmentPage>
  );
}
