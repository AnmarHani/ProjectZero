// SPDX-License-Identifier: AGPL-3.0-only

import { button, copy, expect, screen, space, test, writing } from "./helpers.js";

type Form = { id: string; revision: number; address: string; draft: object };

test("somebody who is not signed in answers a public form, and only its owner reads the answer", async ({
  visit,
}, info) => {
  test.skip(info.project.name !== "chromium-desktop");
  const owner = await visit("manager");
  const headers = await writing(owner);
  const title = "Harvest visit " + Date.now().toString(36);
  const call = async (method: string, path: string, data?: object) => {
    const answer = await owner.request.fetch(`/api/pz/${path}`, { method, headers, data });
    expect(answer.ok()).toBe(true);
    return (answer.status() === 204 ? undefined : await answer.json()) as Form;
  };
  const made = await call("POST", "forms/", {});
  const form = `forms/${made.id}/`;
  const address = new URL(made.address).pathname;
  try {
    const items = [
      { id: "name", type: "short_text", title: "Who is coming?", required: true },
      { id: "wish", type: "long_text", title: "What would you like to see?" },
    ];
    await call("PATCH", form, { draft: { ...made.draft, title, items }, revision: made.revision });
    await call("POST", `${form}publish/`);

    // Until it is open to anybody, a visitor does not learn that there is a form.
    const visitor = await visit();
    await visitor.goto(address);
    await expect(visitor.getByRole("status")).toHaveText(copy("questionnaires.page.not_there"));
    await expect(visitor.getByText(title)).toHaveCount(0);

    await call("PATCH", form, { settings: { who: "anybody" } });
    await visitor.reload();
    await expect(visitor.getByRole("heading", { name: title, exact: true })).toBeVisible();
    await expect(visitor.getByText(copy("questionnaires.page.keeps.no_name"), { exact: true })).toBeVisible();
    await screen(visitor, "public-form");
    await button(visitor, "questionnaires.page.send").click();
    const name = visitor.getByRole("textbox", { name: /^Who is coming\?/ });
    await expect(name).toBeFocused();
    await expect(name).toHaveAccessibleDescription(copy("questionnaires.wrong.required"));
    await name.fill("Dana from next door");
    await button(visitor, "questionnaires.page.send").click();
    await expect(visitor.getByRole("heading", { name: copy("questionnaires.end.thanks"), exact: true })).toBeVisible();
    await screen(visitor, "public-form-end");

    await owner.goto(`${space}/forms/${made.id}/?tab=answers`);
    await expect(owner.getByText("Dana from next door").first()).toBeVisible();
    const colleague = await visit("member");
    expect((await colleague.request.get(`/api/pz/${form}answers/`)).status()).toBe(404);
  } finally {
    await call("DELETE", form);
  }
});
