// SPDX-License-Identifier: AGPL-3.0-only

import { TemplatesOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { TemplatesList } from "@/orgdesk/templates/templates-list";

/** "Templates" in the section "More" of the sidebar (FR-24.5). */
export default function TemplatesPage() {
  const { t } = useTranslation();
  return (
    <>
      <PageHead title={t("od-templates:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={t("od-templates:title")}
                      icon={<TemplatesOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                />
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <div className="vertical-scrollbar scrollbar-md h-full w-full overflow-y-auto">
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-6 py-8">
          <p className="text-body-sm-regular text-secondary">{t("od-templates:about")}</p>
          <TemplatesList />
        </div>
      </div>
    </>
  );
}
