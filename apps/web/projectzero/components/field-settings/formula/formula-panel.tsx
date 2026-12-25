// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import type { TPanelProps } from "../type-panels";
import { ProjectZeroFormulaEditor } from "./formula-editor";

export function FormulaPanel({
  config,
  place,
  projectId,
  formulaId,
  onConfigChange,
  onFormulaChecked,
  errors,
}: TPanelProps) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-2 text-body-xs-regular text-secondary">
      <ProjectZeroFormulaEditor
        value={config.source ?? ""}
        onChange={(source) => onConfigChange({ source })}
        scope={place}
        projectId={projectId}
        fieldId={formulaId}
        onChecked={onFormulaChecked}
        saveError={errors.config}
      />
      <p>{t("pz-field-settings:formula.viewers")}</p>
      {formulaId && <p>{t("pz-field-settings:formula.recalculate")}</p>}
    </div>
  );
}
