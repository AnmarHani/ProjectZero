// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import type { TField, TFieldChange } from "@/projectzero/fields/types";
import { draftOf, fieldOf, fillPairsOf, keptDefault, problemsOf, saveField, withFilled } from "./draft";
import type { TDraft } from "./draft";

const PLACE = { project: "p" };
const texts = (en: string) => ({ en, ar: "" });
const option = (key: string, name = key, id: string | null = null) => ({
  key,
  id,
  label: texts(name),
  color: "#112233",
});
const draft = (change: Partial<TDraft>): TDraft => ({ ...draftOf(null), name: texts("Channel"), ...change });

/** Keeps a field as the server does: it names the options, and archives those that are left out. */
const server = () => {
  let field = fieldOf(draftOf(null));
  const write = ({ options, ...values }: Partial<TFieldChange>) => {
    const now = options?.map(({ id, label, color }) => ({
      id: id ?? `id of ${label.en}`,
      label: { ...label, label: label.en },
      color,
      archived: false,
    }));
    const gone = field.options.filter(({ id }) => !now?.some((one) => one.id === id));
    field = {
      ...field,
      ...(values as Partial<TField>),
      id: "f",
      options: now
        ? [...now, ...gone.map(({ id, label, color }) => ({ id, label, color, archived: true }))]
        : field.options,
    };
    return Promise.resolve(field);
  };
  return {
    create: mock.fn((_place: unknown, values: TFieldChange) => write(values)),
    update: mock.fn((_id: string, values: Partial<TFieldChange>) => write(values)),
  };
};

test("a field is saved in one call, without the empty line at the end of its options", async () => {
  const service = server();
  const options = [option("a", "Print"), option("b", "Web"), option("c", " ")];
  const { field } = await saveField(service, PLACE, null, draft({ type: "dropdown", config: { options } }));
  assert.deepEqual(
    field.options.map(({ id }) => id),
    ["id of Print", "id of Web"]
  );
  assert.equal(service.update.mock.callCount(), 0);
});

test("a default that names a new option follows in a second call, with the ID that the option got", async () => {
  const service = server();
  const options = [option("k", "Print", "x"), option("a", "Radio"), option("b", "Web")];
  const values = draft({ type: "labels", default: ["k", "b"], config: { options } });
  const { field, refused } = await saveField(service, PLACE, null, values);
  assert.equal(service.create.mock.calls[0].arguments[1].default, null);
  assert.deepEqual(service.update.mock.calls[0].arguments, ["f", { default: ["x", "id of Web"] }]);
  assert.deepEqual(field.default, ["x", "id of Web"]);
  assert.equal(refused, undefined);
});

test("when the second call fails, the field and its default can be sent again without making a second field", async () => {
  const service = server();
  const by = { code: "network", message: "", details: {} };
  service.update.mock.mockImplementationOnce(() => Promise.reject(by));
  const values = draft({ type: "dropdown", default: "a", config: { options: [option("a", "Print")] } });
  const { field, refused } = await saveField(service, PLACE, null, values);
  assert.equal(refused?.by, by);
  assert.equal(refused?.draft.default, "a");

  const again = await saveField(service, PLACE, field, refused?.draft ?? values);
  assert.equal(service.create.mock.callCount(), 1);
  assert.equal(service.update.mock.callCount(), 2);
  assert.equal(again.field.default, "id of Print");
});

test("only money has a currency, and only a list has options", async () => {
  const service = server();
  const config = { currency: "KWD", options: [option("a", "Print")] };
  await saveField(service, PLACE, null, draft({ type: "money", config }));
  await saveField(service, PLACE, null, draft({ type: "labels", config }));
  const [money, labels] = service.create.mock.calls.map(({ arguments: [, values] }) => values);
  assert.deepEqual([money.config, money.options], [{ currency: "KWD" }, []]);
  assert.deepEqual([labels.config, labels.options.length], [{}, 1]);
});

test("what is missing is found before the server is asked", () => {
  assert.deepEqual(problemsOf(draft({ name: texts(" ") })), { name: "no_name" });
  assert.deepEqual(problemsOf(draft({ type: "dropdown" })), { options: "no_option" });
  const renamed = { options: [option("a", "", "a")] };
  assert.deepEqual(problemsOf(draft({ type: "labels", config: renamed })), { options: "no_name" });
  const money = { type: "money" as const, config: { currency: "USD", options: [] } };
  assert.deepEqual(problemsOf(draft({ ...money, default: "10.005" })), { default: "too_many_decimals" });
  assert.deepEqual(problemsOf(draft({ ...money, default: null, required: true })), {});
});

test("a removed option is not a default any more, and an archived one is not offered for a change", () => {
  const options = [option("a"), option("b")];
  assert.equal(keptDefault("a", options), "a");
  assert.equal(keptDefault("c", options), null);
  assert.deepEqual(keptDefault(["a", "c"], options), ["a"]);
  assert.equal(keptDefault(["c"], options), null);
  const old = { id: "old", label: { ...texts("Old"), label: "Old" }, color: "", archived: true };
  assert.deepEqual(draftOf({ ...fieldOf(draftOf(null)), options: [old] }).config.options, []);
});

test("the Translate button sees the name, the help and the options of a list, and writes back into the right one", () => {
  const list = draft({ type: "dropdown", config: { options: [option("a", "Email"), option("b", "Phone")] } });
  assert.deepEqual(
    fillPairsOf(list).map(({ key, about }) => [key, about]),
    [
      ["name", "field"],
      ["help", "help"],
      ["option:a", "option"],
      ["option:b", "option"],
    ]
  );
  assert.equal(fillPairsOf({ ...list, type: "text" }).length, 2);

  const filled = withFilled(withFilled(list, "option:b", "ar", "هاتف"), "help", "ar", "كيف وصل الطلب");
  assert.deepEqual(
    filled.config.options.map(({ label }) => label),
    [texts("Email"), { en: "Phone", ar: "هاتف" }]
  );
  assert.deepEqual(filled.help, { en: "", ar: "كيف وصل الطلب" });
  assert.equal(filled.name.en, "Channel");
});

test("a formula keeps only its ID source and has no manual inputs", async () => {
  const service = server();
  const initial = draft({
    type: "formula",
    required: true,
    edit_roles: ["role"],
    config: { options: [], currency: "USD", source: "{Cost}", source_ids: "{#cost}", result_type: "money:USD" },
  });
  const editing = draftOf(fieldOf(initial));
  assert.equal(editing.config.source, "{#cost}");
  const { field } = await saveField(service, PLACE, null, editing);
  assert.deepEqual(field.config, { source: "{#cost}" });
  assert.deepEqual([field.required, field.default, field.edit_roles], [false, null, []]);
});
