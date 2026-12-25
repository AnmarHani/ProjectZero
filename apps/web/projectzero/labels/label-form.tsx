// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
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
import { useTranslation } from "@plane/i18n";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { getRandomLabelColor, LABEL_COLOR_OPTIONS } from "@plane/constants";
import { ColorSwatchPicker } from "@plane/blocks/common";
import { labelService, type TSharedLabel } from "./label.service";

type Props = {
  departmentId?: string;
  label?: TSharedLabel;
  close: () => void;
  saved: () => void;
};

export function LabelForm({ departmentId, label, close, saved }: Props) {
  const { t } = useTranslation();
  const [names, setNames] = useState(label?.name ?? { en: "", ar: "" });
  const [color, setColor] = useState(() => label?.color ?? getRandomLabelColor());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string>();
  const fill = useFill([{ key: "name", about: "label", ...names }], (_key, side, text) =>
    setNames((now) => ({ ...now, [side]: text }))
  );

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (saving) return;
    const name = trimNames(names);
    if (!name.en && !name.ar) {
      setError(t("pz-common:name.needed"));
      return;
    }
    setSaving(true);
    try {
      if (label) await labelService.edit(label.id, { name, color });
      else await labelService.create(departmentId, { name, color });
      saved();
      close();
    } catch (reason) {
      setError((reason as TPzError).message || t("pz-common:try_again"));
      setSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !saving && close()}>
      <DialogContent size="md">
        <form onSubmit={(event) => void submit(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{label ? t("pz-labels:edit") : t("pz-labels:add")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <FillBar fill={fill} />
                <NameFields
                  value={names}
                  onChange={(value) => {
                    setNames(value);
                    setError(undefined);
                  }}
                  proposed={fill.proposedOf("name")}
                  error={error}
                />
                <fieldset className="min-w-0">
                  <legend className="mb-2 text-body-xs-medium text-primary">{t("pz-labels:color")}</legend>
                  <ColorSwatchPicker colors={LABEL_COLOR_OPTIONS} value={color} onChange={setColor} />
                </fieldset>
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              disabled={saving}
              label={t("common.cancel")}
              onClick={close}
            />
            <Button
              variant="primary"
              type="submit"
              size="md"
              stretch="auto"
              loading={saving}
              label={label ? t("pz-labels:save") : t("pz-labels:add")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
