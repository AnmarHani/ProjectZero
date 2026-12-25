// SPDX-License-Identifier: AGPL-3.0-only

import { compact } from "lodash-es";
import { problemOf } from "@/projectzero/components/forms/validate";
import { trimNames } from "@/projectzero/components/name-fields";
import { WITH_OPTIONS } from "@/projectzero/components/request-types/types";
import type { TTexts } from "@/projectzero/components/request-types/types";
import { idsOf } from "@/projectzero/fields/types";
import type { TField, TFieldChange, TFieldConfig, TFieldType, TFieldValue } from "@/projectzero/fields/types";
import type { TPlace } from "@/projectzero/services/access.service";
import type { fieldService } from "@/projectzero/services/field.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TFillPair, TSide } from "@/projectzero/ai/fill";

/** `id` is null until the option is saved. The default of a draft names its options by `key`, which never changes. */
export type TDraftOption = { key: string; id: string | null; label: TTexts; color: string };

/** Everything that only some types have. Each type fills in its own part, see `FIELD_TYPE_PANELS`. */
export type TDraftConfig = TFieldConfig & { options: TDraftOption[] };

/** What the dialog holds while somebody fills it in. */
export type TDraft = Omit<TFieldChange, "config" | "options"> & { config: TDraftConfig };

/** A code for each input that has to be put right. */
export type TFieldErrors = Partial<Record<keyof TFieldChange, string>>;

/**
 * A file belongs to one work item, so there is none that fits them all. A work item or a department that is set
 * beforehand may be closed to whoever makes the next one, and then the server refuses the value.
 */
export const WITHOUT_DEFAULT = new Set<TFieldType>(["file", "files", "department", "relation", "formula"]);

const isBlank = ({ en, ar }: TTexts) => !en.trim() && !ar.trim();

export const draftOf = (field: TField | null): TDraft => {
  if (!field) {
    const empty = { en: "", ar: "" };
    const rest = { required: false, default: null, view_roles: [], edit_roles: [] };
    return { type: "text", name: empty, help: empty, ...rest, config: { options: [] } };
  }
  const { type, name, help, required, default: value, config, options, view_roles, edit_roles } = field;
  return {
    type,
    name: { en: name.en, ar: name.ar },
    help: { en: help.en, ar: help.ar },
    required,
    default: value,
    view_roles,
    edit_roles,
    config: {
      ...config,
      ...(type === "formula" && { source: config.source_ids ?? config.source }),
      options: options
        .filter(({ archived }) => !archived)
        .map(({ id, label, color }) => ({ key: id, id, label: { en: label.en, ar: label.ar }, color })),
    },
  };
};

/** The field as it would be, for the inputs of the dialog. */
export const fieldOf = ({ name, help, config, ...draft }: TDraft): TField => ({
  ...draft,
  id: "preview",
  key: "preview",
  scope: { kind: "project", id: null },
  name: { ...name, label: "" },
  help: { ...help, label: "" },
  config,
  options: config.options
    .filter(({ label }) => !isBlank(label))
    .map(({ key, label, color }) => ({ id: key, label: { ...label, label: "" }, color, archived: false })),
  can_edit: true,
  hidden_at: null,
  purge_at: null,
});

/** Without what is not an option any more. */
export const keptDefault = (value: TFieldValue, options: TDraftOption[]): TFieldValue => {
  const has = (key: unknown) => options.some((option) => option.key === key);
  if (Array.isArray(value)) return value.some(has) ? idsOf(value).filter(has) : null;
  return has(value) ? value : null;
};

/** A new option that nobody named is left out, like the empty line at the end of a list. */
const keptOptions = ({ type, config }: TDraft) =>
  WITH_OPTIONS.has(type) ? config.options.filter(({ id, label }) => id !== null || !isBlank(label)) : [];

/** What can be seen to be wrong without asking the server, by the codes that it would use. */
export const problemsOf = (draft: TDraft): TFieldErrors => {
  const problems: TFieldErrors = {};
  if (isBlank(draft.name)) problems.name = "no_name";
  if (WITH_OPTIONS.has(draft.type)) {
    const options = keptOptions(draft);
    if (options.length === 0) problems.options = "no_option";
    else if (options.some(({ label }) => isBlank(label))) problems.options = "no_name";
  }
  const wrongDefault = problemOf({ ...draft, required: false }, draft.default);
  if (wrongDefault) problems.default = wrongDefault;
  return problems;
};

type TSaved = {
  field: TField;
  /** Why the field was saved without its default, and the draft with the IDs that its options have now. */
  refused?: { by: TPzError; draft: TDraft };
};

/**
 * Saves a new field, or the changes of one. A default names its option by ID, and a new option has none before it is
 * saved, so such a default follows in a second call.
 */
export const saveField = async (
  service: Pick<typeof fieldService, "create" | "update">,
  place: TPlace,
  field: TField | null,
  draft: TDraft
): Promise<TSaved> => {
  const options = keptOptions(draft);
  const { currency, source } = draft.config;
  const wanted = new Set<unknown>([draft.default].flat());
  const chosen = options.filter(({ key }) => wanted.has(key));
  const isLater = chosen.some(({ id }) => id === null);
  const defaultOf = (ids: (string | null)[]) => (Array.isArray(draft.default) ? compact(ids) : (ids[0] ?? null));
  const now = chosen.length > 0 ? defaultOf(chosen.map(({ id }) => id)) : draft.default;

  const values: TFieldChange = {
    ...draft,
    name: trimNames(draft.name),
    help: trimNames(draft.help),
    default: isLater ? null : now,
    config: draft.type === "formula" ? { source } : draft.type === "money" && currency ? { currency } : {},
    ...(draft.type === "formula" && { required: false, default: null, edit_roles: [] }),
    options: options.map(({ id, label, color }) => ({ ...(id && { id }), label: trimNames(label), color })),
  };
  const saved = await (field ? service.update(field.id, values) : service.create(place, values));
  if (!isLater) return { field: saved };

  // The server gives them back in the order in which it got them.
  const ids = saved.options.filter(({ archived }) => !archived).map(({ id }) => id);
  const savedOptions = options.map(({ key, label, color }, at) => ({ key, label, color, id: ids[at] }));
  try {
    const value = defaultOf(savedOptions.filter((_, at) => chosen.includes(options[at])).map(({ id }) => id));
    return { field: await service.update(saved.id, { default: value }) };
  } catch (refusal) {
    const next = { ...draft, config: { ...draft.config, options: savedOptions } };
    return { field: saved, refused: { by: refusal as TPzError, draft: next } };
  }
};

/** The key of an option's name among the texts that the Translate button fills in. */
export const optionKey = (key: string) => `option:${key}`;

/** The texts of a draft that the Translate button can fill in: its name, its help and the names of its options. */
export const fillPairsOf = (draft: TDraft): TFillPair[] => [
  { key: "name", about: "field", ...draft.name },
  { key: "help", about: "help", context: draft.name, ...draft.help, max: 2000 },
  ...(WITH_OPTIONS.has(draft.type)
    ? draft.config.options.map(({ key, label }) => ({
        key: optionKey(key),
        about: "option" as const,
        context: draft.name,
        ...label,
      }))
    : []),
];

/** The draft with one filled-in text written in. */
export const withFilled = (draft: TDraft, key: string, side: TSide, text: string): TDraft => {
  if (key === "name" || key === "help") return { ...draft, [key]: { ...draft[key], [side]: text } };
  const options = draft.config.options.map((option) =>
    optionKey(option.key) === key ? { ...option, label: { ...option.label, [side]: text } } : option
  );
  return { ...draft, config: { ...draft.config, options } };
};
