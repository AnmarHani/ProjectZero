// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { APIRequestContext, Locator, Page } from "@playwright/test";
import { button, choose, copy, expect, headersFor, language, planeCopy, screen, space, test } from "./helpers.js";

const projectsPath = `/api/workspaces${space}/projects/`;
const named = (key: string, values: Record<string, string>) =>
  Object.entries(values).reduce((text, [name, value]) => text.replace(`{${name}}`, value), copy(key));

/** What a program gets that sends this secret. `request` has no session of a person. */
const call = async (request: APIRequestContext, secret: string, path: string) =>
  (await request.get("/api/v1/" + path, { headers: { Authorization: "Bearer " + secret } })).status();

const row = (page: Page, name: string) =>
  page.getByRole("listitem").filter({ has: page.getByText(name, { exact: true }) });

async function menu(page: Page, name: string, key: string) {
  await page.getByRole("button", { name: named("units.more", { name }), exact: true }).click();
  await page.getByRole("menuitem", { name: copy(key), exact: true }).click();
}

/** Reads the secret from the window that shows it, and closes the window. */
async function takeSecret(page: Page, picture: string) {
  const once = page.getByRole("dialog").filter({ hasText: copy("tokens.secret.once") });
  await expect(once).toBeVisible();
  await screen(page, picture);
  const secret = await once.locator("code").first().innerText();
  expect(secret).toMatch(/^pz_/);
  await expect(once.locator("code").nth(1)).toContainText(secret);
  await button(once, "tokens.secret.done").click();
  await expect(once).toBeHidden();
  await expect(page.getByText(secret)).toHaveCount(0);
  return secret;
}

async function makeToken(page: Page, name: string, areas: string[], places?: string) {
  await button(page, "tokens.new").click();
  const form = page.getByRole("dialog");
  await form.getByRole("textbox", { name: planeCopy("common", "name"), exact: true }).fill(name);
  if (places) {
    await form.getByRole("radio", { name: copy("tokens.form.some"), exact: true }).click();
    await form.getByRole("combobox", { name: copy("tokens.form.choose_places") }).click();
    await page.getByRole("option").filter({ hasText: places }).first().click();
    await page.keyboard.press("Escape");
  }
  // oxlint-disable-next-line no-await-in-loop -- one pointer clicks one box after the other
  for (const area of areas) await form.getByRole("checkbox", { name: area, exact: true }).click();
  return form;
}

const send = async (form: Locator, key: string) => form.getByRole("button", { name: copy(key), exact: true }).click();

test("a program works with a token until it is revoked, and a service account until it is paused", async ({
  visit,
  request,
}, info) => {
  const arabic = language() === "ar";
  test.skip(info.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(180_000);
  const suffix = randomUUID().slice(0, 6);
  const manager = await visit("manager");
  const admin = await visit("admin");
  const projects = (await (await manager.request.get(projectsPath)).json()) as {
    id: string;
    identifier: string;
    name: string;
  }[];
  const project = projects.find(({ identifier }) => identifier === "ORC")!;
  const { results: areas } = (await (await manager.request.get("/api/pz/me/tokens/areas/")).json()) as {
    results: { area: string; name: string }[];
  };
  const reads = (area: string) =>
    named("tokens.form.one.read", { area: areas.find((each) => each.area === area)!.name });

  // A person's own token, for one project.
  const own = (arabic ? "التقرير الأسبوعي " : "Weekly report ") + suffix;
  await manager.goto("/settings/profile/api-tokens/");
  const form = await makeToken(manager, own, [reads("work")], project.name);
  await screen(manager, "new-token");
  await send(form, "tokens.make");
  const first = await takeSecret(manager, "token-secret");
  await expect(row(manager, own)).toContainText(project.name);
  expect(await call(request, first, "me/")).toBe(200);

  await menu(manager, own, "tokens.rotate.menu");
  const rotating = manager.getByRole("dialog");
  await rotating.getByRole("radio", { name: copy("tokens.rotate.now"), exact: true }).click();
  await screen(manager, "rotate-token");
  await send(rotating, "tokens.rotate.do");
  const second = await takeSecret(manager, "rotated-token");
  expect(await call(request, first, "me/")).toBe(401);
  expect(await call(request, second, "me/")).toBe(200);
  await screen(manager, "tokens");

  // A program with an account of its own.
  const program = (arabic ? "الاستيراد الليلي " : "Nightly import ") + suffix;
  let account: string | undefined;
  // Nobody can give a program more than they have themselves, and an administrator reads no project without a role in it.
  const place = { project: project.id };
  const { roles } = (await (
    await manager.request.get("/api/pz/grants/", { params: { place: JSON.stringify(place) } })
  ).json()) as { roles: { id: string; key: string | null }[] };
  const { id: adminId } = (await (await admin.request.get("/api/users/me/")).json()) as { id: string };
  const lent = await manager.request.post("/api/pz/grants/", {
    headers: await headersFor(manager),
    data: {
      place,
      role: roles.find(({ key }) => key === "reader")!.id,
      audience: [{ kind: "person", id: adminId }],
    },
  });
  expect(lent.status(), await lent.text()).toBe(201);
  const { id: grantId } = (await lent.json()) as { id: string };
  try {
    await admin.goto(space + "/settings/api/");
    await button(admin, "tokens.account.new").click();
    const making = admin.getByRole("dialog");
    await making.getByRole("textbox", { name: planeCopy("common", "name"), exact: true }).fill(program);
    await making
      .getByRole("textbox", { name: copy("tokens.account.purpose") })
      .fill(arabic ? "ينقل الطلبات الجديدة كل ليلة." : "Brings new orders in every night.");
    await screen(admin, "new-service-account");
    const made = admin.waitForResponse(
      (response) => response.url().endsWith("/api/pz/service-accounts/") && response.request().method() === "POST"
    );
    await send(making, "tokens.account.make");
    const { id } = (await (await made).json()) as { id: string };
    account = id;
    await expect(admin).toHaveURL(new RegExp(`/settings/api/${account}/?$`));

    await button(admin, "tokens.role.add").click();
    const giving = admin.getByRole("dialog");
    await choose(admin, giving.getByLabel(copy("roles.place"), { exact: true }), project.name);
    await choose(
      admin,
      giving.getByRole("button", { name: new RegExp("^" + copy("access.grants.choose_role")) }),
      arabic ? "قارئ" : "Reader"
    );
    await screen(admin, "service-account-role");
    await send(giving, "tokens.role.add");
    await expect(admin.getByRole("list", { name: copy("tokens.role.roles") })).toContainText(project.name);

    await send(await makeToken(admin, program, [reads("work")]), "tokens.make");
    const secret = await takeSecret(admin, "service-account-secret");
    expect(await call(request, secret, "me/")).toBe(200);
    await screen(admin, "service-account");

    await button(admin, "tokens.account.pause").click();
    await button(admin.getByRole("alertdialog"), "tokens.account.pause").click();
    await expect(admin.getByText(copy("tokens.account.is_paused"), { exact: true })).toBeVisible();
    expect(await call(request, secret, "me/")).toBe(401);

    // Every token of the organization, and a rule that would stop those in use.
    await admin.goto(space + "/settings/api/");
    await admin.getByRole("tab", { name: copy("tokens.settings.tokens"), exact: true }).click();
    await expect(row(admin, own)).toBeVisible();
    await screen(admin, "all-tokens");
    await admin.getByRole("switch", { name: copy("tokens.rules.personal"), exact: true }).click();
    const asking = admin.getByRole("alertdialog", { name: copy("tokens.rules.confirm") });
    await expect(asking).toBeVisible();
    await screen(admin, "token-rules");
    await admin.keyboard.press("Escape");
    await expect(asking).toBeHidden();
    await expect(admin.getByRole("switch", { name: copy("tokens.rules.personal"), exact: true })).toBeChecked();
  } finally {
    if (account)
      await admin.request.delete(`/api/pz/service-accounts/${account}/`, { headers: await headersFor(admin) });
    await manager.request.delete(`/api/pz/grants/${grantId}/`, { headers: await headersFor(manager) });
  }

  await menu(manager, own, "tokens.revoke.menu");
  await button(manager.getByRole("alertdialog"), "tokens.revoke.do").click();
  // Behind the open window the row counts as hidden before anything is revoked.
  await expect(manager.getByRole("alertdialog")).toBeHidden();
  await expect(row(manager, own)).toBeHidden();
  expect(await call(request, second, "me/")).toBe(401);
});
