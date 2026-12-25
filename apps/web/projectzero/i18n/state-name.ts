// SPDX-License-Identifier: AGPL-3.0-only

import { isArabic } from "./literal";

/** A state or a label. Plane's `name` is the English one, and a manager can add an Arabic one. */
type TNamed = { name: string; name_ar?: string };

/** The states that Plane gives to each new project. It stores these names as data, so no catalogue reaches them. The
 *  server has the same list in `projectzero/locale/ar/states.json`. */
const STANDARD = new Map([
  ["Backlog", "الأعمال المتراكمة"],
  ["Todo", "للتنفيذ"],
  ["In Progress", "قيد التنفيذ"],
  ["Blocked", "متوقف"],
  ["Done", "مكتمل"],
  ["Cancelled", "ملغى"],
  ["Triage", "الفرز"],
]);

const views = new WeakMap<object, object>();
const stored = new WeakMap<object, TNamed>();

const arabicStateName = ({ name, name_ar }: TNamed) => name_ar || STANDARD.get(name);

/** The name in the reader's language. A name that a person typed in one language only stays as it is. */
export const stateName = (state: TNamed): string => (isArabic() && arabicStateName(state)) || state.name;
export const labelName = (label: TNamed): string => (isArabic() && label.name_ar) || label.name;

/** The thing as the screens show it: `name` is in the reader's language. Each thing keeps one view of itself, which
 *  follows its changes and the language. Whoever saves a state or a label takes it from `stateMap` or `labelMap`, where
 *  the stored name is. */
function shown<T extends TNamed>(thing: T, nameOf: (thing: TNamed) => string): T {
  let view = views.get(thing);
  if (!view) {
    view = new Proxy(thing, {
      get: (target, key) => (key === "name" ? nameOf(target) : Reflect.get(target, key)),
    });
    views.set(thing, view);
    stored.set(view, thing);
  }
  return view as T;
}

export const shownState = <T extends TNamed>(state: T): T => shown(state, stateName);
export const shownLabel = <T extends TNamed>(label: T): T => shown(label, labelName);

/** What a search looks in: the Arabic and the English name both find it. */
export function stateSearchText(state: TNamed): string {
  const { name, name_ar } = stored.get(state) ?? state;
  return `${name} ${arabicStateName({ name, name_ar }) ?? ""}`.trim();
}

export function labelSearchText(label: TNamed): string {
  const { name, name_ar } = stored.get(label) ?? label;
  return `${name} ${name_ar ?? ""}`.trim();
}

/** For the settings, which show both: the name that a manager gave for readers of the other language. */
export function otherName(thing: TNamed): string {
  const { name, name_ar } = stored.get(thing) ?? thing;
  return (name_ar && (isArabic() ? name : name_ar)) || "";
}

/** Edit both original names, even when the reader sees the Arabic one in Plane's name field. */
export function storedNames(thing: TNamed) {
  const { name, name_ar } = stored.get(thing) ?? thing;
  return { en: name, ar: name_ar ?? "" };
}
