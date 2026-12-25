// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useMemo, useRef, useState } from "react";
import { isEmpty, omit } from "lodash-es";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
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
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { useTranslation } from "@plane/i18n";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import { NameFields } from "@/projectzero/components/name-fields";
import { isFileType } from "@/projectzero/fields/types";
import type { TField, TFieldType, TFieldValue } from "@/projectzero/fields/types";
import type { TPlace } from "@/projectzero/services/access.service";
import { fieldService } from "@/projectzero/services/field.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { orgSettingsService } from "@/projectzero/services/org-settings.service";
import {
  draftOf,
  fieldOf,
  fillPairsOf,
  keptDefault,
  problemsOf,
  saveField,
  withFilled,
  WITHOUT_DEFAULT,
} from "./draft";
import type { TDraft, TDraftConfig, TFieldErrors } from "./draft";
import { FieldRoleSelect } from "./role-select";
import { FIELD_TYPE_PANELS } from "./type-panels";
import { TypePicker } from "./type-picker";
import { WITH_OPTIONS } from "@/projectzero/components/request-types/types";

type Props = {
  projectId: string;
  /** Null for a new one. */
  field: TField | null;
  /** Whether the person may make a field for every project. */
  canShare: boolean;
  /** Called after every save, also after one that leaves the dialog open. */
  onSaved: () => Promise<unknown>;
  onClose: () => void;
};

type TLoss = { from: TFieldType; to: TFieldType; count: number };

/** A custom field of a project, new or to be changed, with a preview of its input. */
export function FieldDialog({ projectId, field: first, canShare, onSaved, onClose }: Props) {
  const { t } = useTranslation();
  const { data: organization } = useSWR("pz-org-settings", orgSettingsService.load);
  const form = useRef<HTMLFormElement>(null);
  const [field, setField] = useState(first);
  const [written, setWritten] = useState(() => draftOf(first));
  const [isShared, setIsShared] = useState(first?.scope.kind === "organization");
  const [tried, setTried] = useState<TFieldValue>();
  const [errors, setErrors] = useState<TFieldErrors>({});
  const [loss, setLoss] = useState<TLoss | null>(null);
  const [message, setMessage] = useState("");
  const [checked, setChecked] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  const draft: TDraft = { ...written, config: { currency: organization?.currency, ...written.config } };
  const { type, config } = draft;
  const isFormula = type === "formula";
  const restricted = field?.type === "formula" && field.config.source_ids == null && field.config.source == null;
  const cannotSave = restricted || (isFormula && (!checked || !!errors.config));
  const place = useMemo<TPlace>(
    () => (isShared ? { organization: true } : { project: projectId }),
    [isShared, projectId]
  );
  const preview = fieldOf(draft);
  const Panel = FIELD_TYPE_PANELS[type];
  const fill = useFill(fillPairsOf(written), (key, side, text) =>
    setWritten((before) => withFilled(before, key, side, text))
  );

  // Whoever presses the button at the end may not see what is wrong at the top.
  useEffect(() => {
    if (!isEmpty(errors) || loss)
      form.current?.querySelector<HTMLElement>('[aria-invalid="true"], [data-pz-invalid]')?.focus();
  }, [errors, loss]);

  const change = (values: Partial<TDraft>) => {
    setWritten((before) => ({ ...before, ...values }));
    const touched = Object.keys(values);
    if (touched.some((key) => key in errors)) setErrors(omit(errors, touched));
  };
  const changeType = (next: TFieldType) => {
    setChecked(null);
    change({ type: next, default: null });
    setTried(undefined);
    setLoss(null);
  };
  const changeConfig = (values: Partial<TDraftConfig>) => {
    const { options } = values;
    if ("source" in values) setMessage("");
    change({
      config: { ...written.config, ...values },
      ...(options && { default: keptDefault(written.default, options) }),
    });
    setErrors(omit(errors, ["config", "options", "default"]));
  };

  const refuse = ({ code, message: reason, details }: TPzError) => {
    if (code === "invalid_field") setErrors(details.fields as TFieldErrors);
    if (code === "type_change_loses_values" && field)
      return setLoss({ from: field.type, to: type, count: Number(details.count) });
    const [problem] = Array.isArray(details.problems) ? details.problems : [];
    setMessage(problem?.message || reason || t("pz-common:try_again"));
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (cannotSave || isSaving) return;
    setMessage("");
    const problems = problemsOf(draft);
    if (!isEmpty(problems)) return setErrors(problems);
    const ready = isFormula && checked ? { ...draft, config: { ...config, source: checked } } : draft;
    setIsSaving(true);
    try {
      const { field: saved, refused } = await saveField(
        fieldService,
        place,
        field,
        isShared ? { ...ready, view_roles: [], edit_roles: [] } : ready
      );
      await onSaved();
      if (!refused) return onClose();
      // The field is there now. Saving again must change it and not make a second one.
      setField(saved);
      setWritten(refused.draft);
      refuse(refused.by);
      setMessage(t("pz-field-settings:default_not_saved"));
    } catch (refusal) {
      refuse(refusal as TPzError);
    }
    setIsSaving(false);
  };

  const textOf = (code: string | undefined) => code && t(`pz-field-settings:error.${code}`);
  const typeName = (one: TFieldType) => t(`pz-field-settings:type.${one}`);
  const lossText =
    loss &&
    t("pz-field-settings:type.loses_values", {
      from: typeName(loss.from),
      to: typeName(loss.to),
      count: loss.count,
    });
  const places = [
    { value: "project", label: t("pz-field-settings:used_in.project") },
    ...(canShare || isShared ? [{ value: "organization", label: t("pz-field-settings:used_in.organization") }] : []),
  ];

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="xl">
        <form ref={form} noValidate onSubmit={(event) => void submit(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(`pz-field-settings:${field ? "edit" : "add"}`)}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              {/* Plane's select is never narrower than 288 px, and the preview has to hold one. */}
              <div className={isFormula ? "pb-2" : "grid gap-6 pb-2 lg:grid-cols-[minmax(0,1fr)_20rem]"}>
                <fieldset disabled={restricted} className="flex min-w-0 flex-col gap-4">
                  {restricted ? (
                    <p className="text-body-xs-regular text-secondary">{t("pz-field-settings:formula.restricted")}</p>
                  ) : (
                    <TypePicker value={type} onChange={changeType} error={lossText ?? textOf(errors.type)} />
                  )}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="sm:col-span-2">
                      <FillBar fill={fill} />
                    </div>
                    <NameFields
                      value={draft.name}
                      onChange={(name) => change({ name })}
                      error={textOf(errors.name)}
                      proposed={fill.proposedOf("name")}
                    />
                    {(["en", "ar"] as const).map((language) => (
                      <InputField
                        key={language}
                        size="lg"
                        orientation="vertical"
                        type="text"
                        maxLength={2000}
                        dir={language === "ar" ? "rtl" : "ltr"}
                        lang={language}
                        label={t(`pz-field-settings:help.${language}`)}
                        value={draft.help[language]}
                        onChange={(event) => change({ help: { ...draft.help, [language]: event.target.value } })}
                        error={language === "en" ? textOf(errors.help) : undefined}
                        hint={fill.isProposed("help", language) ? t("pz-ai:fill.proposed") : undefined}
                      />
                    ))}
                  </div>
                  {Panel && !restricted && (
                    <Panel
                      field={preview}
                      config={config}
                      onConfigChange={changeConfig}
                      place={place}
                      projectId={projectId}
                      formulaId={field?.type === "formula" ? field.id : undefined}
                      onFormulaChecked={setChecked}
                      errors={{ config: textOf(errors.config), options: textOf(errors.options) }}
                      proposed={fill.isProposed}
                    />
                  )}
                  <SelectField
                    size="lg"
                    label={t("pz-field-settings:used_in.title")}
                    options={places}
                    value={isShared ? "organization" : "project"}
                    onValueChange={(value) => {
                      setChecked(null);
                      setIsShared(value === "organization");
                    }}
                    // A field never changes its place, because values at the old one would be left behind.
                    disabled={!!field || places.length === 1}
                  />
                  {/* The field brings 8 px of its own, which the fields above do not have. */}
                  {!isFormula && (
                    <div className="-ms-2">
                      <SwitchField
                        size="md"
                        switchSize="sm"
                        label={t("pz-field-settings:required.title")}
                        description={t(`pz-field-settings:required.${type === "checkbox" ? "tick" : "value"}`)}
                        checked={draft.required}
                        onCheckedChange={(required) => change({ required })}
                      />
                    </div>
                  )}
                  {!WITHOUT_DEFAULT.has(type) && (!WITH_OPTIONS.has(type) || preview.options.length > 0) && (
                    <FieldInput
                      key={type}
                      field={{
                        ...preview,
                        id: "default",
                        name: {
                          en: "",
                          ar: "",
                          label: t(`pz-field-settings:default.${type === "checkbox" ? "tick" : "value"}`),
                        },
                        help: { en: "", ar: "", label: "" },
                        required: false,
                      }}
                      projectId={projectId}
                      value={draft.default}
                      onChange={(value) => change({ default: value === "" || value === false ? null : value })}
                      error={errors.default}
                    />
                  )}
                  {isShared ? (
                    !isFormula && (
                      <p className="text-body-xs-regular text-tertiary">{t("pz-field-settings:roles.shared")}</p>
                    )
                  ) : (
                    <>
                      <FieldRoleSelect
                        id="pz-field-view-roles"
                        label={t("pz-field-settings:roles.view")}
                        // The file follows the limits of its field.
                        description={isFileType(type) ? t("pz-field-settings:roles.view_file") : undefined}
                        value={draft.view_roles}
                        onChange={(view_roles) => change({ view_roles })}
                        error={textOf(errors.view_roles)}
                      />
                      {!isFormula && (
                        <FieldRoleSelect
                          id="pz-field-edit-roles"
                          label={t("pz-field-settings:roles.edit")}
                          description={t("pz-field-settings:roles.edit_hint")}
                          value={draft.edit_roles}
                          onChange={(edit_roles) => change({ edit_roles })}
                          error={textOf(errors.edit_roles)}
                        />
                      )}
                    </>
                  )}
                </fieldset>
                {!isFormula && (
                  <section aria-label={t("pz-field-settings:preview.title")}>
                    <div className="sticky top-0 flex flex-col gap-3 rounded-lg border border-subtle bg-layer-1 p-4">
                      <h3 className="text-caption-md-medium text-tertiary">{t("pz-field-settings:preview.title")}</h3>
                      {isFileType(type) ? (
                        <p className="text-body-xs-regular text-secondary">{t("pz-field-settings:preview.file")}</p>
                      ) : (
                        <FieldInput
                          key={type}
                          field={{
                            ...preview,
                            name: { ...preview.name, label: t("pz-field-settings:preview.no_name") },
                          }}
                          projectId={projectId}
                          value={tried === undefined ? draft.default : tried}
                          onChange={setTried}
                        />
                      )}
                    </div>
                  </section>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            {/* Here it is seen wherever the form is scrolled to. */}
            {message && (
              <p role="alert" className="me-auto min-w-0 text-body-xs-regular text-danger-primary">
                {message}
              </p>
            )}
            <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("common.cancel")} />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              disabled={cannotSave}
              loading={isSaving}
              label={field ? t("save") : t("pz-field-settings:add")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
