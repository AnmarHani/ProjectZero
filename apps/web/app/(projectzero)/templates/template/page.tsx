// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { TemplatesOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { NotFound } from "@/projectzero/components/not-found";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import { TemplateEditor } from "@/projectzero/templates/editor/editor";
import type { Route } from "./+types/page";

/** A template's own page. Who may not see the template finds no template here. */
export default function TemplateRoute({ params: { workspaceSlug, templateId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  // Read once: the editor keeps the draft from then on, and saving it answers with the template as it is.
  const { data, error, mutate } = useSWR(["pz-template", templateId], () => templateService.read(templateId), {
    revalidateOnFocus: false,
    revalidateIfStale: false,
    revalidateOnReconnect: false,
  });

  if ((error as TPzError | undefined)?.code === "not_found") return <NotFound />;

  const body = () => {
    if (data) return <TemplateEditor key={data.id} first={data} />;
    if (error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-templates:editor.could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    return <p className="text-body-sm-regular text-tertiary">{t("pz-templates:editor.loading")}</p>;
  };

  return (
    <>
      <PageHead title={data?.name.label ?? t("pz-templates:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={t("pz-templates:title")}
                      href={`/${workspaceSlug}/templates`}
                      icon={<TemplatesOutline className="size-4 text-tertiary" />}
                    />
                  }
                />
                {data && <Breadcrumbs.Item component={<BreadcrumbLink label={data.name.label} isLast />} />}
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <div className="vertical-scrollbar scrollbar-md h-full w-full overflow-y-auto">
        <div className="mx-auto flex w-full max-w-6xl flex-col px-6 py-8">{body()}</div>
      </div>
    </>
  );
}
