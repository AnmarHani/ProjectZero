// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import useSWR, { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import {
  Combobox,
  ComboboxChip,
  ComboboxChips,
  ComboboxCollection,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxGroup,
  ComboboxGroupLabel,
  ComboboxItem,
  ComboboxList,
} from "@makeplane/propel/components/combobox";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Field, FieldHelperText, FieldLabelGroup } from "@makeplane/propel/components/field";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import { OrgdeskAudiencePicker } from "@/orgdesk/components/audience-picker";
import { isolated } from "@/orgdesk/i18n/label";
import { useTree } from "@/orgdesk/places/use-tree";
import type { TEntry } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type {
  TTemplate,
  TTemplateDetail,
  TTemplatePlace,
  TTemplatePlaceKind,
} from "@/orgdesk/services/template.service";
import { useAccess } from "@/orgdesk/store/use-access";

const KINDS: TTemplatePlaceKind[] = ["organization", "department", "folder", "project"];
const keyOf = ({ kind, id }: TTemplatePlace) => `${kind}:${id ?? ""}`;
const isSame = (one: TTemplatePlace, other: TTemplatePlace) => keyOf(one) === keyOf(other);

/**
 * The places where the person may offer a template, as the server allows it: the organization for who looks after
 * its settings, a department and its folders for who runs it, and a project where one may add work items.
 */
function useOfferedPlaces(): TTemplatePlace[] {
  const { t } = useTranslation();
  const { can } = useAccess();
  const { tree } = useTree();
  const { projectsWithCreatePermissions } = useUser();
  const { getProjectById } = useProject();
  const everywhere = can("dept.settings.manage");
  const runs = (tree?.departments ?? []).filter((department) => everywhere || department.can.includes("settings"));
  const projects = Object.keys(projectsWithCreatePermissions ?? {}).flatMap((id): TTemplatePlace[] => {
    const project = getProjectById(id);
    return project && !project.archived_at ? [{ kind: "project", id, label: project.name }] : [];
  });
  projects.sort((one, other) => one.label.localeCompare(other.label));
  return [
    ...(can("org.settings.manage")
      ? [{ kind: "organization" as const, id: null, label: t("od-templates:share.organization") }]
      : []),
    ...runs.map((department): TTemplatePlace => ({ kind: "department", id: department.id, label: department.label })),
    ...runs.flatMap((department) =>
      department.children
        .filter((node) => node.kind === "folder")
        .map(
          (folder): TTemplatePlace => ({
            kind: "folder",
            id: folder.id,
            label: `${department.label} / ${folder.label}`,
          })
        )
    ),
    ...projects,
  ];
}

type PickerProps = { value: TTemplatePlace[]; onChange: (places: TTemplatePlace[]) => void; disabled?: boolean };

/** "Offer it in": the organization, departments, folders and projects, chosen as chips. */
const PlacePicker = observer(function PlacePicker({ value, onChange, disabled }: PickerProps) {
  const { t } = useTranslation();
  const offered = useOfferedPlaces();
  // A place it is offered in stays a choice, even where the person could not add it now.
  const all = [...offered, ...value.filter((place) => !offered.some((one) => isSame(one, place)))];
  const sections = KINDS.map((kind) => ({ kind, items: all.filter((place) => place.kind === kind) })).filter(
    ({ items }) => items.length > 0
  );
  const label = t("od-templates:share.places");

  return (
    <Field disabled={disabled}>
      <FieldLabelGroup size="lg" orientation="vertical" label={label} />
      <Combobox<TTemplatePlace, true>
        multiple
        modal={false}
        items={sections}
        value={value}
        onValueChange={(places, { reason }) => reason !== "escape-key" && onChange(places)}
        onOpenChange={(_, { reason, event }) => reason === "escape-key" && event.stopImmediatePropagation()}
        itemToStringLabel={(place) => place.label}
        isItemEqualToValue={isSame}
        filter={(place, query) => place.label.toLowerCase().includes(query.trim().toLowerCase())}
        disabled={disabled}
      >
        <div className="whitespace-nowrap [&>*>div]:max-w-72 [&>*>input]:min-w-32">
          <ComboboxChips<TTemplatePlace> size="lg" placeholder={t("od-templates:share.type_a_place")}>
            {(place) => (
              <ComboboxChip
                key={keyOf(place)}
                label={place.label}
                remove={
                  <IconButton
                    variant="ghost"
                    size="xs"
                    aria-label={t("od-templates:share.remove", { name: place.label })}
                    icon={<Icon icon={CloseOutline} />}
                  />
                }
              />
            )}
          </ComboboxChips>
        </div>
        <ComboboxContent>
          <ComboboxEmpty>{t("od-templates:share.no_place")}</ComboboxEmpty>
          <ComboboxList aria-label={label}>
            {({ kind, items }: (typeof sections)[number]) => (
              <ComboboxGroup key={kind} items={items}>
                {kind !== "organization" && (
                  <ComboboxGroupLabel>{t(`od-templates:share.kind.${kind}`)}</ComboboxGroupLabel>
                )}
                <ComboboxCollection>
                  {(place: TTemplatePlace) => <ComboboxItem key={keyOf(place)} value={place} label={place.label} />}
                </ComboboxCollection>
              </ComboboxGroup>
            )}
          </ComboboxList>
        </ComboboxContent>
      </Combobox>
      <FieldHelperText size="lg" hint={t("od-templates:share.places_hint")} />
    </Field>
  );
});

type Props = {
  template: TTemplate;
  onClose: () => void;
  /** With the template as the server now has it. */
  onShared?: (template: TTemplateDetail) => void;
};

/**
 * "Share" (design 11.14, "Sharing"): who may use the template and where it is offered. Sharing lets people read and
 * use it and gives no access to anything else; the dialog says whose names travel with it and that the managers of the
 * project it was saved from are told.
 */
export function ShareTemplateDialog({ template, onClose, onShared }: Props) {
  const { t } = useTranslation();
  const { mutate } = useSWRConfig();
  const { data, error, mutate: reload } = useSWR(["od-template", template.id], () => templateService.read(template.id));
  const [audience, setAudience] = useState<TEntry[] | null>(null);
  const [places, setPlaces] = useState<TTemplatePlace[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");

  useEffect(() => {
    if (!data || audience !== null) return;
    setAudience(data.sharing.audience);
    setPlaces(data.sharing.places);
  }, [data, audience]);

  const save = async () => {
    if (!audience || !places) return;
    setBusy(true);
    setFailure("");
    try {
      const answer = await templateService.share(template.id, audience, places);
      await mutate((key) => Array.isArray(key) && ["od-templates", "od-template"].includes(key[0] as string));
      const nobody = audience.length === 0 && places.length === 0;
      setToast({ type: "success", title: t(nobody ? "od-templates:share.private" : "od-templates:share.saved") });
      onShared?.(answer);
      onClose();
    } catch (refusal) {
      setFailure((refusal as TOdError).message || t("od-common:try_again"));
      setBusy(false);
    }
  };

  const named = data?.named_people ?? [];
  const body = () => {
    if (!data || audience === null || places === null)
      return (
        <div className="flex flex-col items-start gap-3 pb-2">
          <p className="text-body-sm-regular text-secondary" role={error ? "alert" : undefined}>
            {error
              ? (error as TOdError).message || t("od-templates:share.could_not_load")
              : t("od-templates:share.reading")}
          </p>
          {error && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void reload()}
            />
          )}
        </div>
      );
    return (
      <div className="flex flex-col gap-4 pb-2">
        <p className="text-body-sm-regular text-secondary">{t("od-templates:share.about")}</p>
        <OrgdeskAudiencePicker
          label={t("od-templates:share.audience")}
          kinds={["everyone", "department", "team", "person"]}
          value={audience}
          onChange={setAudience}
          disabled={busy}
        />
        <PlacePicker value={places} onChange={setPlaces} disabled={busy} />
        {data.source_project && (
          <p className="text-body-sm-regular text-secondary">
            {data.source_project.name
              ? t("od-templates:share.from_project", { project: isolated(data.source_project.name) })
              : t("od-templates:share.from_other_project")}
          </p>
        )}
        {named.length > 0 && (
          <p className="text-body-sm-regular text-secondary">
            {t("od-templates:share.names", {
              count: named.length,
              people: named.map((person) => isolated(person.display_name)).join(", "),
            })}
          </p>
        )}
        {failure && (
          <p className="text-body-sm-regular text-danger-primary" role="alert">
            {failure}
          </p>
        )}
      </div>
    );
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="md">
        <form
          className="contents"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            event.stopPropagation();
            void save();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("od-templates:share.title", { name: template.name.label })}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>{body()}</DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("cancel")}
              disabled={busy}
              onClick={onClose}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t("od-templates:share.save")}
              loading={busy}
              disabled={audience === null}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
