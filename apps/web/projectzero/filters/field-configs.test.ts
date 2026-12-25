// SPDX-License-Identifier: AGPL-3.0-only

// From apps/web: ../../packages/i18n/node_modules/.bin/tsx --test projectzero/filters/field-configs.test.ts

import assert from "node:assert/strict";
import { test } from "node:test";
import type {
  IUserLite,
  TDateRangeFilterFieldConfig,
  TMultiSelectFilterFieldConfig,
  TSingleSelectFilterFieldConfig,
} from "@plane/types";
import { COLLECTION_OPERATOR, COMPARISON_OPERATOR, EQUALITY_OPERATOR } from "@plane/types";
import type { TField, TFieldType } from "@/projectzero/fields/types";
import { fieldFilterConfigs, isHiddenFieldCondition } from "./field-configs";
import { withMeOption } from "./me-option";
import { hasFieldCondition, withoutUnseenFieldFilters } from "./visible-fields";

const name = (en: string, ar: string) => ({ en, ar, label: en || ar });

const makeField = (id: string, type: TFieldType, overrides: Partial<TField> = {}): TField => ({
  id,
  key: `customproperty_${id}`,
  type,
  scope: { kind: "project", id: "proj-1" },
  name: name(`Field ${id}`, `حقل ${id}`),
  help: name("", ""),
  required: false,
  default: null,
  config: {},
  options: [
    { id: "opt-1", label: name("Open", "مفتوح"), color: "#00aa00", archived: false },
    { id: "opt-2", label: name("Urgent", ""), color: "#cc0000", archived: false },
    { id: "opt-old", label: name("Archived", "مؤرشف"), color: "#888888", archived: true },
  ],
  view_roles: [],
  edit_roles: [],
  can_edit: true,
  hidden_at: null,
  purge_at: null,
  ...overrides,
});

const members: IUserLite[] = [
  {
    id: "u-1",
    display_name: "Omar",
    first_name: "Omar",
    last_name: "",
    email: "omar@example.com",
    avatar: "",
    avatar_url: "",
  } as unknown as IUserLite,
  {
    id: "u-2",
    display_name: "Huda",
    first_name: "Huda",
    last_name: "",
    email: "huda@example.com",
    avatar: "",
    avatar_url: "",
  } as unknown as IUserLite,
];

test("only the six chip field types get configs, with exact keys and operators", () => {
  const allTypes: TFieldType[] = [
    "dropdown",
    "labels",
    "person",
    "checkbox",
    "date",
    "datetime",
    "text",
    "long_text",
    "number",
    "money",
    "rating",
    "progress",
    "link",
    "file",
    "relation",
  ];
  const configs = fieldFilterConfigs(
    allTypes.map((type) => makeField(type, type)),
    members,
    "en"
  );
  const byId = new Map(configs.map((config) => [config.id, config]));

  assert.deepEqual(
    configs.map((config) => config.id),
    [
      "customproperty_dropdown",
      "customproperty_labels",
      "customproperty_person",
      "customproperty_checkbox",
      "customproperty_date",
      "customproperty_datetime",
    ]
  );

  for (const id of ["customproperty_dropdown", "customproperty_labels", "customproperty_person"] as const) {
    assert.deepEqual([...byId.get(id)!.supportedOperatorConfigsMap.keys()], [COLLECTION_OPERATOR.IN]);
  }
  assert.deepEqual(
    [...byId.get("customproperty_checkbox")!.supportedOperatorConfigsMap.keys()],
    [EQUALITY_OPERATOR.EXACT]
  );
  assert.deepEqual(
    [...byId.get("customproperty_date")!.supportedOperatorConfigsMap.keys()],
    [EQUALITY_OPERATOR.EXACT, COMPARISON_OPERATOR.RANGE]
  );
  assert.deepEqual(
    [...byId.get("customproperty_datetime")!.supportedOperatorConfigsMap.keys()],
    [EQUALITY_OPERATOR.EXACT, COMPARISON_OPERATOR.RANGE]
  );

  assert.equal(byId.get("customproperty_date")!.allowMultipleFilters, true);
  assert.equal(byId.get("customproperty_datetime")!.allowMultipleFilters, true);

  const rangeConfig = byId
    .get("customproperty_date")!
    .supportedOperatorConfigsMap.get(COMPARISON_OPERATOR.RANGE) as TDateRangeFilterFieldConfig<string>;
  assert.equal(rangeConfig.type, "date_range");
});

test("hidden fields produce no config", () => {
  const configs = fieldFilterConfigs(
    [makeField("shown", "dropdown"), makeField("gone", "dropdown", { hidden_at: "2026-12-01T00:00:00Z" })],
    members,
    "en"
  );
  assert.deepEqual(
    configs.map((config) => config.id),
    ["customproperty_shown"]
  );
});

test("archived options are not offered, and active options keep colours and language fallback", async () => {
  const [dropdown] = fieldFilterConfigs([makeField("d1", "dropdown")], members, "ar");
  const operatorConfig = dropdown.supportedOperatorConfigsMap.get(
    COLLECTION_OPERATOR.IN
  ) as TMultiSelectFilterFieldConfig<string>;
  const options =
    typeof operatorConfig.getOptions === "function" ? await operatorConfig.getOptions() : operatorConfig.getOptions;

  assert.deepEqual(
    options.map((option) => ({ id: option.id, value: option.value, label: option.label })),
    [
      { id: "opt-1", value: "opt-1", label: "مفتوح" },
      { id: "opt-2", value: "opt-2", label: "Urgent" },
    ]
  );
  assert.ok(options[0].icon);
  assert.equal(operatorConfig.singleValueOperator, EQUALITY_OPERATOR.EXACT);
});

test("checkbox uses string true/false values with localized labels", async () => {
  const [enBox] = fieldFilterConfigs([makeField("c1", "checkbox")], members, "en");
  const [arBox] = fieldFilterConfigs([makeField("c1", "checkbox")], members, "ar");

  const enConfig = enBox.supportedOperatorConfigsMap.get(
    EQUALITY_OPERATOR.EXACT
  ) as TSingleSelectFilterFieldConfig<string>;
  const arConfig = arBox.supportedOperatorConfigsMap.get(
    EQUALITY_OPERATOR.EXACT
  ) as TSingleSelectFilterFieldConfig<string>;
  const enOptions = typeof enConfig.getOptions === "function" ? await enConfig.getOptions() : enConfig.getOptions;
  const arOptions = typeof arConfig.getOptions === "function" ? await arConfig.getOptions() : arConfig.getOptions;

  assert.deepEqual(
    enOptions.map((option) => ({ value: option.value, label: option.label })),
    [
      { value: "true", label: "Yes" },
      { value: "false", label: "No" },
    ]
  );
  assert.deepEqual(
    arOptions.map((option) => ({ value: option.value, label: option.label })),
    [
      { value: "true", label: "نعم" },
      { value: "false", label: "لا" },
    ]
  );
});

test("a field without a name in the person's language falls back to the other", () => {
  const configs = fieldFilterConfigs(
    [
      makeField("only-en", "date", { name: name("Cost centre", "") }),
      makeField("only-ar", "date", { name: name("", "مركز التكلفة") }),
    ],
    members,
    "ar"
  );
  assert.equal(configs[0].label, "Cost centre");
  assert.equal(configs[1].label, "مركز التكلفة");

  const englishConfigs = fieldFilterConfigs(
    [
      makeField("only-en", "date", { name: name("Cost centre", "") }),
      makeField("only-ar", "date", { name: name("", "مركز التكلفة") }),
    ],
    members,
    "en"
  );
  assert.equal(englishConfigs[0].label, "Cost centre");
  assert.equal(englishConfigs[1].label, "مركز التكلفة");
});

test("person field lists members with the real IDs", async () => {
  const withMe = withMeOption(members, "u-2", "Me");
  assert.deepEqual(
    withMe.map((member) => ({ id: member.id, display_name: member.display_name })),
    [
      { id: "u-2", display_name: "Me" },
      { id: "u-1", display_name: "Omar" },
    ]
  );
  assert.deepEqual(withMeOption(members, "missing", "Me"), members);
  assert.deepEqual(withMeOption(members, undefined, "Me"), members);

  const [person] = fieldFilterConfigs([makeField("p1", "person")], withMe, "en");
  const operatorConfig = person.supportedOperatorConfigsMap.get(
    COLLECTION_OPERATOR.IN
  ) as TMultiSelectFilterFieldConfig<string>;
  const options =
    typeof operatorConfig.getOptions === "function" ? await operatorConfig.getOptions() : operatorConfig.getOptions;
  assert.deepEqual(
    options.map((option) => ({ id: option.id, value: option.value, label: option.label })),
    [
      { id: "u-2", value: "u-2", label: "Me" },
      { id: "u-1", value: "u-1", label: "Omar" },
    ]
  );
});

test("unseen custom field conditions are identified and stripped without emptying Plane conditions", () => {
  const allowed = new Set(["customproperty_seen"]);
  const configs = new Map<string, { isEnabled: boolean }>([
    ["customproperty_seen", { isEnabled: true }],
    ["customproperty_off", { isEnabled: false }],
    ["priority", { isEnabled: false }],
  ]);

  assert.equal(
    isHiddenFieldCondition("customproperty_seen", (key) => configs.get(key)),
    false
  );
  assert.equal(
    isHiddenFieldCondition("customproperty_off", (key) => configs.get(key)),
    true
  );
  assert.equal(
    isHiddenFieldCondition("customproperty_missing", (key) => configs.get(key)),
    true
  );
  assert.equal(
    isHiddenFieldCondition("priority", (key) => configs.get(key)),
    false
  );

  assert.equal(hasFieldCondition({ priority__in: "high" }), false);
  assert.equal(hasFieldCondition({ and: [{ customproperty_secret__in: "opt-1" }] }), true);

  assert.deepEqual(
    withoutUnseenFieldFilters({ and: [{ customproperty_secret__in: "opt-1" }, { priority__in: "high" }] }, allowed),
    { priority__in: "high" }
  );
  assert.deepEqual(withoutUnseenFieldFilters({ customproperty_secret__in: "opt-1" }, allowed), {});
  assert.deepEqual(
    withoutUnseenFieldFilters(
      { and: [{ customproperty_seen__in: "opt-1" }, { customproperty_secret__in: "opt-2" }] },
      allowed
    ),
    { customproperty_seen__in: "opt-1" }
  );
  assert.deepEqual(withoutUnseenFieldFilters({ customproperty_seen__in: "opt-1" }, undefined), {});
});
