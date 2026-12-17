// SPDX-License-Identifier: AGPL-3.0-only

import { isArabic } from "./literal";

type TNamed = { name: string; name_ar?: string | null };

/** The states that Plane gives to each new project. It stores these names as data, so no catalogue reaches them. The
 *  server has the same list in `orgdesk/locale/ar/states.json`. */
const STANDARD = new Map([
  ["Backlog", "الأعمال المتراكمة"],
  ["Todo", "للتنفيذ"],
  ["In Progress", "قيد التنفيذ"],
  ["Done", "مكتمل"],
  ["Cancelled", "ملغى"],
  ["Triage", "الفرز"],
]);

const views = new WeakMap<object, object>();
const storedStates = new WeakMap<object, TNamed>();

const arabicName = ({ name, name_ar }: TNamed) => name_ar || STANDARD.get(name);

/** The name of a state in the reader's language. A name that a person typed in one language only stays as it is. */
export const stateName = (state: TNamed): string => (isArabic() && arabicName(state)) || state.name;

/** The state as the screens show it: `name` is in the reader's language. Each state keeps one view of itself, which
 *  follows its changes and the language. Whoever saves a state takes it from `stateMap`, where the stored name is. */
export function shownState<T extends TNamed>(state: T): T {
  let view = views.get(state);
  if (!view) {
    view = new Proxy(state, {
      get: (target, key) => (key === "name" ? stateName(target) : Reflect.get(target, key)),
    });
    views.set(state, view);
    storedStates.set(view, state);
  }
  return view as T;
}

/** What a search looks in: the Arabic and the English name both find a state. */
export function stateSearchText(state: TNamed): string {
  const stored = storedStates.get(state) ?? state;
  return `${stored.name} ${arabicName(stored) ?? ""}`.trim();
}
