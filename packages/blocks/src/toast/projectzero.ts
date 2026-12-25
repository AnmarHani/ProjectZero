// SPDX-License-Identifier: AGPL-3.0-only

import type { createToastManager, ToastAction, ToastData } from "@makeplane/propel/components/toast";

type TManager = ReturnType<typeof createToastManager<ToastData>>;
type TToast = { title?: unknown; description?: unknown; data?: ToastData };

let translate = (text: string): string => text;

/** Plane writes most of its pop-up messages in English in its code. The app passes each one through this function. */
export function registerToastTranslator(translator: (text: string) => string): void {
  translate = translator;
}

/** For the few English words that the shared components have themselves, such as "Password is weak". */
export const literal = (text: string): string => translate(text);

const say = <T>(text: T): T => (typeof text === "string" ? (translate(text) as T) : text);
const button = (action: ToastAction): ToastAction => ({ ...action, label: say(action.label) });

function inWords<T>(toast: T): T {
  if (typeof toast === "string") return say(toast);
  if (typeof toast === "function") return ((result: unknown) => inWords(toast(result))) as T;
  const { title, description, data } = toast as TToast;
  return {
    ...toast,
    ...(title === undefined ? {} : { title: say(title) }),
    ...(description === undefined ? {} : { description: say(description) }),
    ...(data?.actions || data?.primaryAction
      ? {
          data: {
            ...data,
            actions: data.actions?.map(button),
            primaryAction: data.primaryAction && button(data.primaryAction),
          },
        }
      : {}),
  };
}

/** The same manager, with translated texts. */
export function translated({ add, update, promise }: TManager): Pick<TManager, "add" | "update" | "promise"> {
  return {
    add: (toast) => add(inWords(toast)),
    update: (id, toast) => update(id, inWords(toast)),
    promise: (value, toasts) =>
      promise(value, {
        loading: inWords(toasts.loading),
        success: inWords(toasts.success),
        error: inWords(toasts.error),
      }),
  };
}
