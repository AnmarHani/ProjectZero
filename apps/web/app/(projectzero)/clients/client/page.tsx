// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "react-router";
import { CustomersOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { ClientPage } from "@/projectzero/clients/client-page";
import { useClient } from "@/projectzero/clients/use-clients";

/** One client, with its projects that the reader may open. */
export default function OneClientPage() {
  const { t } = useTranslation();
  const { workspaceSlug = "", clientId = "" } = useParams();
  const { data: client } = useClient(clientId);
  return (
    <>
      <PageHead title={client?.name ?? t("pz-clients:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      href={`/${workspaceSlug}/clients`}
                      label={t("pz-clients:title")}
                      icon={<CustomersOutline className="size-4 text-tertiary" />}
                    />
                  }
                />
                {client && <Breadcrumbs.Item component={<BreadcrumbLink label={client.name} isLast />} />}
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <ContentWrapper>
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-page-x py-6">
          <ClientPage clientId={clientId} />
        </div>
      </ContentWrapper>
    </>
  );
}
