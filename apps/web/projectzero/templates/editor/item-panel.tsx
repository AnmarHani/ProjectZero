/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { AddOutline, CloseOutline, DeleteOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { TemplateEffort } from "@/projectzero/effort/template-effort";
import type { TPayload } from "@/projectzero/services/template.service";
import { changeItem, itemsOf, PRIORITIES } from "../draft";
import type { TItem } from "../draft";
import { TypeChip } from "../fields/type-chip";
import { FieldRows } from "../fields/field-rows";
import { scheduledAfter } from "../draft-schedule";
import { nameOf } from "./variable-menu";
import { VariableText } from "./variable-text";

export const GROUPS = ["backlog", "unstarted", "started", "blocked", "completed", "cancelled"] as const;
const LINKS = ["FS", "SS", "FF", "SF", "relates_to"] as const;
type Link = { from: number; to: number; type: string; lag_days?: number };
type Props = {
  doc: TPayload;
  item: TItem;
  readOnly: boolean;
  change: (edit: (now: TPayload) => TPayload) => void;
  onClose: () => void;
  onNew: () => void;
};

function Dependencies({ doc, change, item, readOnly }: Omit<Props, "onClose" | "onNew">) {
  const { t } = useTranslation();
  const [type, setType] = useState<(typeof LINKS)[number]>("FS");
  const [from, setFrom] = useState("");
  const links = (doc.links ?? []) as Link[];
  const before = links.filter((link) => link.to === item.n);
  const others = itemsOf(doc).filter((row) => row.n !== item.n && !before.some((link) => link.from === row.n));
  const title = (n: number) => n + " · " + (itemsOf(doc).find((row) => row.n === n)?.title ?? "");
  const add = () => {
    if (!others.some((row) => String(row.n) === from)) return;
    change((now) => ({ ...now, links: [...(now.links ?? []), { from: Number(from), to: item.n, type }] }));
    setFrom("");
  };
  return (
    <section className="flex flex-col gap-2 border-t border-subtle pt-3">
      <h4 className="text-body-sm-medium">{t("pz-templates:editor.properties.dependencies")}</h4>
      {before.map((link) => (
        <div key={link.from} className="flex items-center gap-1 text-body-xs-regular">
          <span className="min-w-0 flex-1">
            <bdi>{title(link.from)}</bdi> · {t("pz-templates:editor.properties." + link.type)}
            {link.lag_days ? " · " + t("pz-templates:editor.properties.lag", { days: link.lag_days }) : ""}
          </span>
          {!readOnly && (
            <IconButton
              variant="ghost"
              size="sm"
              icon={<Icon icon={DeleteOutline} />}
              aria-label={t("pz-templates:editor.properties.remove_link", { n: link.from })}
              onClick={() =>
                change((now) => {
                  const without = {
                    ...now,
                    links: (now.links as Link[]).filter((row) => row.from !== link.from || row.to !== item.n),
                  };
                  return scheduledAfter(item, now.links) === link.from
                    ? changeItem(without, item.n, { start: undefined })
                    : without;
                })
              }
            />
          )}
        </div>
      ))}
      {!readOnly && others.length > 0 && (
        <>
          <SelectField
            size="md"
            label={t("pz-templates:editor.properties.predecessor")}
            value={from}
            onValueChange={(key) => setFrom(key ?? "")}
            options={[
              { value: "", label: t("pz-templates:editor.properties.select") },
              ...others.map((row) => ({ value: String(row.n), label: title(row.n) })),
            ]}
          />
          <SelectField
            size="md"
            label={t("pz-templates:editor.properties.link_type")}
            value={type}
            onValueChange={(key) => key && setType(key)}
            options={LINKS.map((value) => ({ value, label: t("pz-templates:editor.properties." + value) }))}
          />
          <Button
            size="sm"
            variant="secondary"
            stretch="auto"
            disabled={!from}
            label={t("pz-templates:editor.properties.link")}
            onClick={add}
          />
        </>
      )}
    </section>
  );
}

export const ItemPanel = observer(function ItemPanel({ doc, change, item, readOnly, onClose, onNew }: Props) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const {
    getUserDetails,
    workspace: { workspaceMemberIds, isUserSuspended },
  } = useMember();
  const [label, setLabel] = useState("");
  const copy = (key: string) => t("pz-templates:editor.properties." + key);
  const set = (part: Partial<TItem>) => change((now) => changeItem(now, item.n, part));
  const assignees = item.assignees ?? [];
  const labels = item.labels ?? [];
  const named = assignees.some((person) => "user" in person);
  const people = [
    { value: "creator", label: copy("creator") },
    ...doc.variables
      .filter((v) => v.type === "person")
      .map((v) => ({ value: "var:" + v.key, label: nameOf(v, currentLocale) })),
    ...(workspaceMemberIds ?? []).flatMap((id) => {
      const person = getUserDetails(id);
      return person && !isUserSuspended(id, workspaceSlug ?? "")
        ? [{ value: "user:" + id, label: person.display_name }]
        : [];
    }),
  ];
  const chosen = assignees.map((p) => ("user" in p ? "user:" + p.user : "var" in p ? "var:" + p.var : "creator"));
  const conditions = doc.variables.filter((v) => v.type === "yes_no" || (v.type === "choice" && v.options?.length));
  const condition = conditions.find((v) => v.key === item.only_when?.var);
  const remove = (name: string, click: () => void) =>
    !readOnly && (
      <IconButton
        variant="ghost"
        size="sm"
        icon={<Icon icon={CloseOutline} />}
        aria-label={t("pz-templates:editor.properties.remove", { name })}
        onClick={click}
      />
    );
  const text = { variables: doc.variables, readOnly, onNew };
  return (
    <section
      id="pz-template-panel"
      tabIndex={-1}
      className="flex min-w-0 flex-col gap-3 rounded-lg border border-subtle bg-surface-1 p-4 outline-none"
      aria-label={t("pz-templates:editor.item_number", { n: item.n })}
      onKeyDown={(event) => {
        if (event.key === "Escape" && !event.defaultPrevented) onClose();
      }}
    >
      <header className="flex items-center justify-between gap-2">
        <h3 className="text-body-md-medium">{t("pz-templates:editor.item_number", { n: item.n })}</h3>
        <IconButton
          variant="ghost"
          size="sm"
          aria-label={t("close")}
          icon={<Icon icon={CloseOutline} />}
          onClick={onClose}
        />
      </header>
      <VariableText
        {...text}
        id="pz-panel-title"
        label={copy("title")}
        value={item.title}
        onChange={(title) => set({ title })}
      />
      {doc.kind !== "project" && (
        <>
          <TypeChip value={item.type} disabled={readOnly} onChange={(type) => set({ type })} />
          <FieldRows doc={doc} item={item} change={change} readOnly={readOnly} />
        </>
      )}
      <h4 className="text-body-sm-medium">{copy("description")}</h4>
      <VariableText
        {...text}
        id={"pz-description-" + item.n}
        label={copy("description")}
        multiline
        value={item.description_html ?? ""}
        onChange={(description_html) => set({ description_html })}
      />
      <div className="grid grid-cols-2 gap-2">
        <SelectField
          size="md"
          label={copy("group")}
          disabled={readOnly}
          value={item.state?.group ?? ""}
          options={[
            { value: "", label: copy("default") },
            ...GROUPS.map((value) => ({ value, label: t("pz-filters:state_group." + value) })),
          ]}
          onValueChange={(group) =>
            set({ state: group ? { ...item.state, group } : item.state?.name ? { name: item.state.name } : undefined })
          }
        />
        <InputField
          size="md"
          orientation="vertical"
          label={copy("state")}
          disabled={readOnly}
          dir="auto"
          value={item.state?.name ?? ""}
          onChange={({ target: { value: name } }) =>
            set({ state: name ? { ...item.state, name } : item.state?.group ? { group: item.state.group } : undefined })
          }
        />
        <SelectField
          size="md"
          label={t("priority")}
          disabled={readOnly}
          value={typeof item.priority === "object" ? "var:" + item.priority.var : (item.priority ?? "none")}
          onValueChange={(value) =>
            set({
              priority:
                !value || value === "none" ? undefined : value.startsWith("var:") ? { var: value.slice(4) } : value,
            })
          }
          options={[
            ...PRIORITIES.map((value) => ({ value, label: t(value) })),
            ...doc.variables
              .filter((v) => v.type === "choice")
              .map((v) => ({ value: "var:" + v.key, label: nameOf(v, currentLocale) })),
          ]}
        />
        <InputField
          size="md"
          orientation="vertical"
          label={copy("estimate")}
          disabled={readOnly}
          value={item.estimate?.value ?? ""}
          onChange={(event) => set({ estimate: event.target.value ? { value: event.target.value } : undefined })}
        />
      </div>
      <TemplateEffort key={item.n} minutes={item.effort} readOnly={readOnly} onChange={(effort) => set({ effort })} />
      <InputField
        size="md"
        orientation="vertical"
        dir="auto"
        label={copy("team")}
        hint={copy("team_help")}
        maxLength={255}
        disabled={readOnly}
        value={item.team?.name ?? ""}
        onChange={(event) => set({ team: event.target.value ? { name: event.target.value } : undefined })}
      />
      <SelectField
        size="md"
        label={copy("assignees")}
        disabled={readOnly}
        value=""
        options={[{ value: "", label: copy("select") }, ...people.filter((p) => !chosen.includes(p.value))]}
        onValueChange={(value) => {
          if (value)
            set({
              assignees: [
                ...assignees,
                value === "creator"
                  ? { role: "creator" }
                  : value.startsWith("user:")
                    ? { user: value.slice(5) }
                    : { var: value.slice(4) },
              ],
            });
        }}
      />
      {chosen.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {chosen.map((key, i) => {
            const name = people.find((p) => p.value === key)?.label ?? t("pz-templates:left");
            return (
              <span className="inline-flex items-center gap-1 rounded-sm bg-layer-2 ps-2 text-body-xs-medium" key={key}>
                <bdi>{name}</bdi>
                {remove(name, () => set({ assignees: assignees.filter((_, index) => index !== i) }))}
              </span>
            );
          })}
        </div>
      )}
      {named && <p className="text-body-xs-regular text-secondary">{copy("named")}</p>}
      {!readOnly && (
        <div className="flex items-end gap-1">
          <div className="min-w-0 flex-1">
            <InputField
              size="md"
              orientation="vertical"
              dir="auto"
              label={copy("labels")}
              value={label}
              onChange={(event) => setLabel(event.target.value)}
            />
          </div>
          <IconButton
            size="md"
            variant="secondary"
            disabled={!label.trim() || labels.some((l) => l.name === label.trim())}
            aria-label={copy("add_label")}
            icon={<Icon icon={AddOutline} />}
            onClick={() => {
              set({ labels: [...labels, { name: label.trim() }] });
              setLabel("");
            }}
          />
        </div>
      )}
      {labels.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {labels.map((l) => {
            const name = (currentLocale === "ar" ? l.name_ar : undefined) || l.name || l.var || "";
            return (
              <span
                key={JSON.stringify(l)}
                className="inline-flex items-center rounded-sm bg-layer-2 ps-2 text-body-xs-medium"
              >
                <bdi>{name}</bdi>
                {remove(name, () => set({ labels: labels.filter((row) => row !== l) }))}
              </span>
            );
          })}
        </div>
      )}
      <SelectField
        size="md"
        label={copy("only_when")}
        disabled={readOnly}
        value={condition?.key ?? ""}
        options={[
          { value: "", label: copy("always") },
          ...conditions.map((v) => ({ value: v.key, label: nameOf(v, currentLocale) })),
        ]}
        onValueChange={(key) => {
          const v = conditions.find((row) => row.key === key);
          set({
            only_when: v ? { var: v.key, is: v.type === "yes_no" ? true : (v.options?.[0]?.key ?? "") } : undefined,
          });
        }}
      />
      {condition && (
        <SelectField
          size="md"
          label={copy("equals")}
          value={String(item.only_when?.is)}
          disabled={readOnly}
          options={
            condition.type === "yes_no"
              ? [
                  { value: "true", label: t("pz-templates:editor.variable.yes") },
                  { value: "false", label: t("pz-templates:editor.variable.no") },
                ]
              : (condition.options ?? []).map((option) => ({
                  value: option.key,
                  label: nameOf({ ...condition, ...option }, currentLocale),
                }))
          }
          onValueChange={(value) =>
            value &&
            set({ only_when: { var: condition.key, is: condition.type === "yes_no" ? value === "true" : value } })
          }
        />
      )}
      <Dependencies item={item} readOnly={readOnly} doc={doc} change={change} />
    </section>
  );
});
