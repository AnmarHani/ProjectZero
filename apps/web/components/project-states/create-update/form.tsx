/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { Button } from "@makeplane/propel/components/button";
import { ColorSwatchPicker } from "@plane/blocks/common";
import { useTranslation } from "@plane/i18n";
import { StateGroupIcon } from "@plane/blocks/icons";
import type { IState, TStateGroups } from "@plane/types";
import { FillBar } from "@/projectzero/ai/fill-bar"; // PROJECTZERO-PATCH(WF1)
import { useFill } from "@/projectzero/ai/use-fill"; // PROJECTZERO-PATCH(WF1)

type TStateForm = {
  data: Partial<IState>;
  onSubmit: (formData: Partial<IState>) => Promise<{ status: string }>;
  onCancel: () => void;
  buttonDisabled: boolean;
  buttonTitle: string;
};

function PopoverButton({ color, group }: { color?: string; group?: TStateGroups }) {
  return (
    <span className="grid size-8 shrink-0 place-items-center rounded-md border border-subtle-1">
      {group ? (
        <StateGroupIcon stateGroup={group} color={color ?? "black"} size="lg" />
      ) : (
        <span className="size-4 rounded-sm transition-colors" style={{ backgroundColor: color ?? "black" }} />
      )}
    </span>
  );
}

export function StateForm(props: TStateForm) {
  const { data, onSubmit, onCancel, buttonDisabled, buttonTitle } = props;
  // plane hooks
  const { t } = useTranslation();
  // states
  // PROJECTZERO-PATCH(W20): the name field keeps its first value, so an edited state had an empty one
  const [formData, setFromData] = useState<Partial<IState> | undefined>(data);
  const [errors, setErrors] = useState<Partial<Record<keyof IState, string>> | undefined>(undefined);

  useEffect(() => {
    if (data && !formData) setFromData(data);
  }, [data, formData]);

  const handleFormData = <T extends keyof IState>(key: T, value: IState[T]) => {
    setFromData((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: "" }));
  };

  // PROJECTZERO-PATCH(WF1) begin: the Translate button fills in the empty one of the two names
  const fill = useFill(
    [{ key: "name", about: "status", en: formData?.name ?? "", ar: formData?.name_ar ?? "", max: 100 }],
    (_key, side, text) => handleFormData(side === "en" ? "name" : "name_ar", text)
  );
  const proposed = (side: "en" | "ar") => (fill.isProposed("name", side) ? t("pz-ai:fill.proposed") : undefined);
  // PROJECTZERO-PATCH(WF1) end

  const formSubmit = async (event: React.MouseEvent<HTMLButtonElement, MouseEvent>) => {
    event.preventDefault();

    const name = formData?.name?.trim() || formData?.name_ar?.trim(); // PROJECTZERO-PATCH(W20): one of the two is enough
    if (!formData || !name) {
      let currentErrors: Partial<Record<keyof IState, string>> = {};
      if (!name) currentErrors = { ...currentErrors, name: t("pz-common:name.needed") }; // PROJECTZERO-PATCH(W20)
      setErrors(currentErrors);
      return;
    }

    try {
      await onSubmit(formData);
    } catch (error) {
      console.log("error", error);
    }
  };

  return (
    <div className="relative rounded-lg border border-subtle bg-layer-2">
      <div className="space-y-3 p-4">
        <div className="flex items-center gap-2.5">
          {/* color */}
          <div className="shrink-0">
            <Popover>
              <PopoverTrigger
                render={
                  <button
                    type="button"
                    className="flex items-center justify-center rounded-md focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
                    aria-label={t("aria_labels.color_picker.open")}
                  >
                    <PopoverButton color={formData?.color} group={data?.group} />
                  </button>
                }
              />
              <PopoverContent variant="rich" side="bottom" align="start">
                <ColorSwatchPicker value={formData?.color} onChange={(hex) => handleFormData("color", hex)} />
              </PopoverContent>
            </Popover>
          </div>
          {/* title */}
          {/* PROJECTZERO-PATCH(W20) */}
          <div className="grid min-w-0 flex-1 grid-cols-1 gap-2.5 sm:grid-cols-2">
            <InputField
              size="lg"
              orientation="vertical"
              id="name"
              type="text"
              name="name"
              aria-label={t("pz-common:name.en")} // PROJECTZERO-PATCH(W20)
              placeholder={t("pz-common:name.en")} // PROJECTZERO-PATCH(W20)
              value={formData?.name}
              onChange={(e) => handleFormData("name", e.target.value)}
              maxLength={100}
              // oxlint-disable-next-line jsx_a11y/no-autofocus
              autoFocus
              error={errors?.name || undefined}
              hint={proposed("en")} // PROJECTZERO-PATCH(WF1)
            />
            {/* PROJECTZERO-PATCH(W20) begin */}
            <InputField
              size="lg"
              orientation="vertical"
              id="name_ar"
              type="text"
              name="name_ar"
              dir="rtl"
              lang="ar"
              aria-label={t("pz-common:name.ar")}
              placeholder={t("pz-common:name.ar")}
              value={formData?.name_ar ?? ""}
              onChange={(e) => handleFormData("name_ar", e.target.value)}
              maxLength={100}
              hint={proposed("ar")} // PROJECTZERO-PATCH(WF1)
            />
            {/* PROJECTZERO-PATCH(W20) end */}
          </div>
        </div>
        <FillBar fill={fill} /> {/* PROJECTZERO-PATCH(WF1) */}
        {/* description */}
        <TextAreaField
          size="lg"
          resize="none"
          autoResize
          maxRows={8}
          id="description"
          name="description"
          aria-label={t("description")}
          placeholder={t("project_settings.states.describe_this_state_for_your_members")} // PROJECTZERO-PATCH(W20)
          value={formData?.description ?? ""}
          onChange={(e) => handleFormData("description", e.target.value)}
          error={errors?.description || undefined}
        />
      </div>
      <div className="flex items-center justify-end gap-3 border-t border-subtle-1 px-4 py-3">
        <Button
          type="button"
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("cancel")} // PROJECTZERO-PATCH(W20)
          disabled={buttonDisabled}
          onClick={onCancel}
        />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={buttonTitle}
          onClick={formSubmit}
          disabled={buttonDisabled}
        />
      </div>
    </div>
  );
}
