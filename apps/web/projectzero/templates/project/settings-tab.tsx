// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { Switch } from "@makeplane/propel/components/switch";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import type { TFeature, TProjectDraft } from "../../services/template.service";
import { VariableText } from "../editor/variable-text";
import { Lead } from "./controls";
import type { Props } from "./controls";
import { editProject } from "./draft";

const features: TFeature[] = ["cycles", "modules", "views", "pages", "intake", "time_tracking"];

export function SettingsTab({ doc, change, readOnly, onNew }: Props) {
  const { t } = useTranslation();
  const text = (key: string) => t("pz-templates:project_editor." + key);
  const project = doc.project ?? {};
  const set = (patch: Partial<TProjectDraft>) => change((now) => editProject(now, patch));
  const estimate = project.estimate;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap gap-3">
        <SelectField<"project" | "list">
          size="md"
          width="fit"
          label={text("kind")}
          value={project.kind ?? "project"}
          disabled={readOnly}
          options={[
            { value: "project", label: t("pz-templates:kind.project") },
            { value: "list", label: text("list") },
          ]}
          onValueChange={(kind) => kind && set({ kind })}
        />
        <Lead doc={doc} readOnly={readOnly} value={project.lead} set={(lead) => set({ lead })} />
      </div>
      <div>
        <div className="mb-1 text-body-sm-medium text-primary">{text("name")}</div>
        <div className="rounded-md border border-subtle">
          <VariableText
            id="pz-project-name"
            label={text("name")}
            variables={doc.variables}
            value={project.name ?? ""}
            readOnly={readOnly}
            onChange={(name) => set({ name })}
            onNew={onNew}
          />
        </div>
      </div>
      <TextAreaField
        size="lg"
        label={t("pz-templates:editor.properties.description")}
        value={project.description ?? ""}
        dir="auto"
        maxLength={5000}
        readOnly={readOnly}
        onChange={(e) => set({ description: e.target.value })}
      />
      <InputField
        size="lg"
        orientation="vertical"
        label={text("status_set")}
        hint={text("set_hint")}
        maxLength={255}
        dir="auto"
        readOnly={readOnly}
        value={project.status_set?.name ?? ""}
        onChange={(e) => set({ status_set: e.target.value ? { name: e.target.value } : null })}
      />
      <fieldset className="divide-y divide-subtle rounded-md border border-subtle px-3">
        <legend className="px-1 text-body-sm-medium text-primary">{text("features")}</legend>
        {features.map((key) => {
          const hidden = project.kind === "list" && (key === "modules" || key === "cycles");
          return (
            <div key={key} className="flex items-center justify-between gap-2 py-2 text-body-sm-regular text-primary">
              {text("feature." + key)}
              <Switch
                size="md"
                aria-label={text("feature." + key)}
                disabled={readOnly || hidden}
                checked={!hidden && (project.features?.[key] ?? key === "pages")}
                onCheckedChange={(checked) => set({ features: { ...project.features, [key]: checked } })}
              />
            </div>
          );
        })}
      </fieldset>
      <SelectField<"none" | "categories" | "points">
        size="md"
        width="fit"
        label={text("scale")}
        disabled={readOnly}
        options={[
          { value: "none", label: text("no_estimate") },
          { value: "categories", label: text("categories") },
          { value: "points", label: text("points") },
        ]}
        value={estimate?.type ?? "none"}
        onValueChange={(type) =>
          set({
            estimate:
              !type || type === "none"
                ? null
                : {
                    name: estimate?.name ?? text(type),
                    type,
                    points: estimate?.points ?? (type === "categories" ? ["S", "M", "L"] : ["1", "2", "3", "5", "8"]),
                  },
          })
        }
      />
      {estimate && (
        <>
          <InputField
            size="lg"
            orientation="vertical"
            label={text("scale_name")}
            dir="auto"
            maxLength={255}
            readOnly={readOnly}
            value={estimate.name}
            onChange={(e) => set({ estimate: { ...estimate, name: e.target.value } })}
          />
          <TextAreaField
            size="lg"
            label={text("values")}
            dir="auto"
            readOnly={readOnly}
            value={estimate.points.join("\n")}
            onChange={(e) => set({ estimate: { ...estimate, points: e.target.value.split("\n") } })}
          />
        </>
      )}
    </div>
  );
}
