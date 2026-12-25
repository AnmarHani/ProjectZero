// SPDX-License-Identifier: AGPL-3.0-only

import { afterEach, expect, it, vi } from "vitest";

const { add, update, promise } = vi.hoisted(() => ({ add: vi.fn(() => "1"), update: vi.fn(), promise: vi.fn() }));
vi.mock("@makeplane/propel/components/toast", () => ({
  createToastManager: () => ({ add, update, promise, close: vi.fn() }),
}));

import { registerToastTranslator } from "./projectzero";
import { setPromiseToast, setToast, updateToast } from "./toast-manager";

const ARABIC: Record<string, string> = {
  "Link copied": "نُسخ الرابط",
  Success: "تم",
  Undo: "تراجع",
  "Loading...": "جارٍ",
};
registerToastTranslator((text) => ARABIC[text] ?? text);
afterEach(() => vi.clearAllMocks());

it("translates the title, the message and the buttons", () => {
  const onClick = vi.fn();
  setToast({ type: "success", title: "Success", message: "Link copied", actionItems: [{ label: "Undo", onClick }] });
  expect(add).toHaveBeenCalledWith(
    expect.objectContaining({
      title: "تم",
      description: "نُسخ الرابط",
      data: expect.objectContaining({ actions: [{ label: "تراجع", onClick }] }),
    })
  );
});

it("leaves an unknown text as it is, and adds no empty fields", () => {
  updateToast("1", { type: "loading", title: "Something new" });
  expect(update).toHaveBeenCalledWith("1", { title: "Something new", timeout: 0, data: { variant: "neutral" } });
});

it("translates what a promise ends with", () => {
  const outcome = { title: "Success", message: (name: string) => name };
  setPromiseToast(Promise.resolve("Link copied"), { success: outcome, error: outcome });
  const [, toasts] = promise.mock.calls[0];
  expect(toasts.loading.title).toBe("جارٍ");
  expect(toasts.success("Link copied")).toMatchObject({ title: "تم", description: "نُسخ الرابط" });
});
