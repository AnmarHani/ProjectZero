// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { ChevronDownOutline, ChevronUpOutline, DeleteOutline } from "@makeplane/propel/icons";
import { ColorPicker } from "@plane/blocks/common";
import { useTranslation } from "@plane/i18n";
import type { TPayload, TRuleAsk, TTemplateLabel, TTemplateLead } from "../../services/template.service";
import { nameOf } from "../editor/variable-menu";
import { defaultColor, limits } from "./draft";

export type Props = {
  doc: TPayload;
  change: (edit: (now: TPayload) => TPayload) => void;
  readOnly: boolean;
  onNew: () => void;
  sample?: TRuleAsk["sample"];
};

type RowProps = {
  index: number;
  count: number;
  name: string;
  readOnly: boolean;
  inUse?: boolean;
  move?: (by: -1 | 1) => void;
  remove: () => void;
  children: ReactNode;
};

export function Row({ index, count, name, readOnly, inUse, move, remove, children }: RowProps) {
  const { t } = useTranslation();
  const label = name || t("pz-templates:project_editor.unnamed", { n: index + 1 });
  return (
    <li className="flex min-w-0 flex-col gap-2 border-b border-subtle py-3">
      <div className="flex items-center gap-1">
        <span className="text-body-xs-medium text-tertiary">{index + 1}</span>
        <bdi className="me-auto truncate text-body-sm-medium text-primary">{label}</bdi>
        {!readOnly && (
          <>
            {move && (
              <>
                <IconButton
                  size="sm"
                  variant="ghost"
                  aria-label={t("pz-templates:editor.variable.move_up", { name: label })}
                  disabled={index === 0}
                  icon={<Icon icon={ChevronUpOutline} />}
                  onClick={() => move(-1)}
                />
                <IconButton
                  size="sm"
                  variant="ghost"
                  aria-label={t("pz-templates:editor.variable.move_down", { name: label })}
                  disabled={index === count - 1}
                  icon={<Icon icon={ChevronDownOutline} />}
                  onClick={() => move(1)}
                />
              </>
            )}
            <IconButton
              size="sm"
              variant="ghost"
              aria-label={t("pz-templates:editor.variable.delete", { name: label })}
              disabled={inUse}
              icon={<Icon icon={DeleteOutline} />}
              onClick={remove}
            />
          </>
        )}
      </div>
      {children}
      {inUse && !readOnly && (
        <p className="text-body-xs-regular text-secondary">{t("pz-templates:project_editor.used")}</p>
      )}
    </li>
  );
}

type RowsProps = {
  part: keyof typeof limits | "views";
  count: number;
  readOnly: boolean;
  add?: () => void;
  children: ReactNode;
};

export function Rows({ part, count, readOnly, add, children }: RowsProps) {
  const { t } = useTranslation();
  return (
    <div className="flex min-w-0 flex-col gap-3">
      {count ? (
        <ol aria-label={t("pz-templates:project_editor.tabs." + part)}>{children}</ol>
      ) : (
        <p className="py-2 text-body-sm-regular text-secondary">{t("pz-templates:project_editor.empty." + part)}</p>
      )}
      {!readOnly && add && part !== "views" && (
        <div>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            disabled={count >= limits[part]}
            label={t("pz-templates:project_editor.add." + part)}
            onClick={add}
          />
        </div>
      )}
    </div>
  );
}

type NamesProps = {
  row: TTemplateLabel;
  readOnly: boolean;
  set: (edit: Partial<TTemplateLabel>) => void;
};

export function Names({ row, readOnly, set }: NamesProps) {
  const { t } = useTranslation();
  const color = row.color || defaultColor;
  return (
    <div className="@container flex min-w-0 items-center gap-3">
      <div className="flex shrink-0 flex-col items-center gap-2">
        <span className="size-4 rounded-full" style={{ backgroundColor: color }} />
        {!readOnly && <ColorPicker value={color} onChange={(next) => set({ color: next })} />}
      </div>
      <div className="grid min-w-0 flex-1 gap-2 @[480px]:grid-cols-2">
        <InputField
          size="md"
          orientation="vertical"
          readOnly={readOnly}
          maxLength={255}
          dir="ltr"
          label={t("pz-common:name.en")}
          value={row.name}
          onChange={(e) => set({ name: e.target.value })}
        />
        <InputField
          size="md"
          orientation="vertical"
          readOnly={readOnly}
          maxLength={255}
          dir="rtl"
          lang="ar"
          label={t("pz-common:name.ar")}
          value={row.name_ar ?? ""}
          onChange={(e) => set({ name_ar: e.target.value })}
        />
      </div>
    </div>
  );
}

type LeadProps = Pick<Props, "doc" | "readOnly"> & {
  value?: TTemplateLead | null;
  set: (lead: TTemplateLead | null) => void;
};

export function Lead({ doc, readOnly, value, set }: LeadProps) {
  const { t, currentLocale } = useTranslation();
  const person = !value ? "" : "var" in value ? "var:" + value.var : "role" in value ? "creator" : "named";
  return (
    <SelectField
      size="md"
      width="fit"
      disabled={readOnly}
      label={t("pz-templates:many.lead")}
      value={person}
      options={[
        { value: "", label: t("pz-templates:project_editor.no_lead") },
        { value: "creator", label: t("pz-templates:editor.properties.creator") },
        ...(person === "named" ? [{ value: "named", label: t("pz-templates:project_editor.named") }] : []),
        ...doc.variables
          .filter((v) => v.type === "person")
          .map((v) => ({ value: "var:" + v.key, label: nameOf(v, currentLocale) })),
      ]}
      onValueChange={(next) => {
        if (next !== "named") set(!next ? null : next === "creator" ? { role: "creator" } : { var: next.slice(4) });
      }}
    />
  );
}
