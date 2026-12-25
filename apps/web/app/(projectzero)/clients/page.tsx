// SPDX-License-Identifier: AGPL-3.0-only

import { CustomersOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { ClientsList } from "@/projectzero/clients/clients-list";

/** "Clients" in the section "More" of the sidebar. */
export default function ClientsPage() {
  const { t } = useTranslation();
  return (
    <>
      <PageHead title={t("pz-clients:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={t("pz-clients:title")}
                      icon={<CustomersOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                />
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <ContentWrapper>
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-page-x py-6">
          <p className="text-body-sm-regular text-secondary">{t("pz-clients:about")}</p>
          <ClientsList />
        </div>
      </ContentWrapper>
    </>
  );
}
