// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { EditOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { LinkItemBlock } from "@/components/home/widgets/links/link-item-block";
import { useUser } from "@/hooks/store/user";
import { DepartmentHeader } from "@/projectzero/components/departments/page";
import { NotFound } from "@/projectzero/components/not-found";
import { openNewRequest } from "@/projectzero/components/requests/new-request/open";
import { RequestTypeIcon } from "@/projectzero/components/requests/type-icon";
import { useTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { Panel, PanelError } from "@/projectzero/your-work/panel";
import { HomeEditor } from "./editor";
import type { TFocus } from "./editor";
import { PinList } from "./pins";
import { PlaceList, withoutTypes } from "./places";
import { departmentHomeService } from "./service";
import type { TDepartmentHome } from "./service";

/**
 * A department's home page: what it is about, its quick links, its pinned docs, what the reader can ask it
 * for and its places. Whoever finds the department in the sidebar may open it; for anyone else it does not exist.
 */
export function DepartmentHome({ code }: { code: string }) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { tree, error: treeError, reload } = useTree();
  const department = tree?.departments.find((one) => one.code === code);
  const {
    data: home,
    error,
    mutate,
  } = useSWR<TDepartmentHome, TPzError>(
    currentUser && department ? ["pz-department-home", currentUser.id, department.id] : null,
    () => departmentHomeService.read(department!.id)
  );
  const [editing, setEditing] = useState<TFocus | null>(null);

  if ((tree && !department) || error?.code === "not_found") return <NotFound />;

  const label = home?.department.label ?? department?.label ?? "";
  const canEdit = !!home?.can.includes("edit");
  const failed = error ?? (tree ? undefined : treeError);

  return (
    <>
      <DepartmentHeader
        label={label}
        actions={
          canEdit &&
          !editing && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<EditOutline />}
              label={t("pz-department-home:edit")}
              onClick={() => setEditing("about")}
            />
          )
        }
      />
      <ContentWrapper>
        {label && <PageHead title={label} />}
        <div className="@container mx-auto flex w-full max-w-[960px] flex-col gap-6 px-page-x py-6">
          {failed ? (
            <Panel title={label}>
              <PanelError text={t("pz-department-home:not_loaded")} retry={() => (error ? mutate() : reload())} />
            </Panel>
          ) : !home ? (
            <Loader className="flex flex-col gap-6">
              <Loader.Item height="48px" />
              <Loader.Item height="140px" />
              <Loader.Item height="140px" />
            </Loader>
          ) : editing ? (
            <HomeEditor
              home={home}
              focus={editing}
              onDone={(saved) => {
                if (saved) void mutate(saved, { revalidate: false });
                setEditing(null);
              }}
            />
          ) : (
            <HomeView home={home} onEdit={setEditing} />
          )}
        </div>
      </ContentWrapper>
    </>
  );
}

function HomeView({ home, onEdit }: { home: TDepartmentHome; onEdit: (focus: TFocus) => void }) {
  const { t } = useTranslation();
  const about = home.about.label.trim();
  const isEmpty = !about && home.links.length === 0 && home.pins.length === 0;
  const canEdit = home.can.includes("edit");
  const places = withoutTypes(home.places);

  return (
    <>
      {isEmpty && canEdit && <Invitation onEdit={onEdit} />}
      {about && (
        <p dir="auto" className="text-body-sm-regular break-words whitespace-pre-line text-secondary">
          {about}
        </p>
      )}
      {home.links.length > 0 && (
        <Panel title={t("pz-department-home:links.title")}>
          {home.links.map(({ id, title, url }) => (
            <LinkItemBlock
              key={id}
              title={title.label}
              url={url}
              onClick={() => window.open(url, "_blank", "noopener,noreferrer")}
            />
          ))}
        </Panel>
      )}
      {home.pins.length > 0 && (
        <Panel title={t("pz-department-home:pins.title")} count={home.pins.length}>
          <PinList pins={home.pins} />
        </Panel>
      )}
      {home.ask.length > 0 && (
        <Panel title={t("pz-department-home:ask.title")}>
          <Row className="flex flex-wrap items-center gap-2 py-4">
            {home.ask.map(({ id, name, icon }) => (
              <Button
                key={id}
                variant="secondary"
                size="sm"
                stretch="auto"
                icon={<RequestTypeIcon type={{ id, icon, label: name.label }} size={14} />}
                label={name.label}
                onClick={() => openNewRequest({ typeId: id })}
              />
            ))}
          </Row>
        </Panel>
      )}
      {places.length > 0 && (
        <Panel title={t("pz-department-home:places.title")}>
          <div className="py-1.5">
            <PlaceList nodes={places} />
          </div>
        </Panel>
      )}
      {isEmpty && !canEdit && home.ask.length === 0 && places.length === 0 && (
        <p className="py-10 text-center text-body-sm-regular text-tertiary">{t("pz-department-home:empty.anyone")}</p>
      )}
    </>
  );
}

/** For whoever may change an empty page. */
function Invitation({ onEdit }: { onEdit: (focus: TFocus) => void }) {
  const { t } = useTranslation();
  return (
    <section className="flex flex-col items-start gap-4 rounded-xl border border-dashed border-subtle-1 px-page-x py-6">
      <p className="text-body-sm-regular text-secondary">{t("pz-department-home:empty.manager")}</p>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-department-home:empty.add_about")}
          onClick={() => onEdit("about")}
        />
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-department-home:empty.add_links")}
          onClick={() => onEdit("links")}
        />
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-department-home:empty.add_pins")}
          onClick={() => onEdit("pins")}
        />
      </div>
    </section>
  );
}
