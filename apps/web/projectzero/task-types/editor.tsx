/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { KeyboardEvent } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { InputField } from "@makeplane/propel/components/input-field";
import { ColorSwatchPicker } from "@plane/blocks/common";
import { getRandomLabelColor, LABEL_COLOR_OPTIONS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { taskTypesService } from "@/projectzero/services/task-types.service";
import type { TTaskType, TTaskTypeInput } from "@/projectzero/services/task-types.service";
import { typeInput } from "./selection";

type Props = {
  projectId: string;
  type: TTaskType | null;
  onSaved: (type: TTaskType) => void;
  onCancel: () => void;
};

/** Inside the picker's popover, and in a window on the page of a project's types. */
export function TaskTypeEditor({ projectId, type, onSaved, onCancel }: Props) {
  const { t, currentLocale } = useTranslation();
  const [draft, setDraft] = useState<TTaskTypeInput>(
    () => type ?? { name_en: "", name_ar: "", is_milestone: false, color: getRandomLabelColor() }
  );
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const save = async () => {
    if (saving) return;
    const input = typeInput(draft);
    if (!input) return setError(t("pz-task-types:required"));
    setSaving(true);
    try {
      onSaved(await taskTypesService.save(projectId, input, type?.id));
    } catch (refusal) {
      const { code, message } = refusal as TPzError;
      setError(code === "name_taken" ? t("pz-task-types:taken") : message || t("pz-task-types:not_saved"));
      setSaving(false);
    }
  };

  // The popover is inside New work item. Enter here only saves the type.
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
    event.preventDefault();
    event.stopPropagation();
    void save();
  };

  const languages = currentLocale === "ar" ? (["ar", "en"] as const) : (["en", "ar"] as const);
  return (
    <div className="flex w-full flex-col gap-3">
      <p className="text-body-xs-regular text-secondary">
        {t(type ? "pz-task-types:edit_hint" : "pz-task-types:new_hint")}
      </p>
      {languages.map((language, index) => (
        <InputField
          key={language}
          size="lg"
          orientation="vertical"
          dir={language === "ar" ? "rtl" : "ltr"}
          label={t(`pz-task-types:${language}`)}
          // oxlint-disable-next-line jsx-a11y/no-autofocus -- the action that opens the editor is no longer mounted
          autoFocus={index === 0}
          maxLength={255}
          value={draft[`name_${language}`]}
          disabled={saving}
          onKeyDown={onKeyDown}
          onChange={(event) => {
            setError("");
            setDraft({ ...draft, [`name_${language}`]: event.target.value });
          }}
        />
      ))}
      <fieldset className="min-w-0" disabled={saving}>
        <legend className="mb-2 text-body-xs-medium text-primary">{t("pz-task-types:color")}</legend>
        <ColorSwatchPicker
          colors={LABEL_COLOR_OPTIONS}
          value={draft.color}
          onChange={(color) => setDraft({ ...draft, color })}
        />
      </fieldset>
      <Checkbox
        label={t("pz-task-types:milestone")}
        checked={draft.is_milestone}
        disabled={saving}
        onCheckedChange={(is_milestone) => setDraft({ ...draft, is_milestone })}
      />
      {error && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button
          type="button"
          variant="secondary"
          size="md"
          stretch="auto"
          disabled={saving}
          label={t("common.cancel")}
          onClick={onCancel}
        />
        <Button
          type="button"
          variant="primary"
          size="md"
          stretch="auto"
          label={t(type ? "save" : "pz-task-types:submit")}
          loading={saving}
          onClick={() => void save()}
        />
      </div>
    </div>
  );
}
