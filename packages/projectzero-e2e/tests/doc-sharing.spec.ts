// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { copy, expect, language, screen, space, test } from "./helpers.js";

test("a selected Doc reader can open it until the owner takes back access", async ({ visit }, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const owner = await visit("manager");
  const reader = await visit("member");
  const root = `/api/workspaces${space}/`;
  const projectList = await owner.request.get(root + "projects/");
  expect(projectList.ok()).toBe(true);
  const projects = (await projectList.json()) as { id: string; identifier: string }[];
  const orchard = projects.find((project) => project.identifier === "ORC");
  expect(orchard).toBeDefined();
  const project = orchard!.id;
  const library = `${root}projects/${project}/pages/`;
  const csrf = await owner.request.get("/auth/get-csrf-token/");
  expect(csrf.ok()).toBe(true);
  const { csrf_token } = (await csrf.json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(owner.url()).origin };
  const title = (arabic ? "دليل التسليم " : "Handover ") + randomUUID().slice(0, 8);
  const created = await owner.request.post(library, { headers, data: { name: title, access: 1 } });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: string };
  const projectDocs = `${space}/projects/${project}/pages/`;
  const webPath = `${projectDocs}${id}/`;
  const sharePath = `/api/pz/docs/${id}/sharing/`;
  const directory = `${space}/docs/?${new URLSearchParams({ q: title })}`;

  try {
    const moreActions = arabic ? "المزيد من الإجراءات" : "More actions";
    expect((await reader.request.get(sharePath)).status()).toBe(404);
    await owner.goto(webPath);
    const more = owner.getByRole("button", { name: moreActions, exact: true });
    const share = owner.getByRole("menuitem", { name: copy("docs.share.title"), exact: true });
    await expect(owner).toHaveTitle(new RegExp(title));
    await more.last().click();
    await share.click();
    const dialog = owner.getByRole("dialog", { name: copy("docs.share.title"), exact: true });
    await dialog.getByRole("radio", { name: copy("docs.share.selected"), exact: true }).click();
    const name = "Member " + language().toUpperCase();
    await dialog.getByPlaceholder(copy("access.type_a_name")).fill(name);
    await owner.getByRole("option").filter({ hasText: name }).click();
    await screen(owner, "doc-share-audience");
    await dialog.locator('button[type="submit"]').press("Enter");
    await expect(dialog).toBeHidden();

    await reader.goto(directory);
    await reader.getByRole("link", { name: new RegExp(title) }).click();
    await expect(reader).toHaveTitle(new RegExp(title));
    const live = await reader.request.get(`${root}pages/${id}/live-access/?action=view`);
    expect(live.ok()).toBe(true);
    expect(await live.json()).toEqual({ project_id: project, read_only: true });
    const readerMore = reader.getByRole("button", { name: moreActions, exact: true }).last();
    await readerMore.click();
    await expect(reader.getByRole("menuitem").first()).toBeVisible();
    await expect(reader.getByRole("menuitem", { name: copy("docs.share.title"), exact: true })).toHaveCount(0);
    await reader.keyboard.press("Escape");
    // An open menu catches every click beside it.
    await expect(reader.getByRole("menu")).toHaveCount(0);
    const nativeRow = reader.getByRole("link", { name: title, exact: true });
    const nativeLibrary = reader.getByRole("navigation", { name: "Breadcrumb" }).locator(`a[href="${projectDocs}"]`);
    const privateTab = reader.getByRole("tab", { name: "Private", exact: true });
    if (!arabic) {
      await nativeLibrary.click();
      await privateTab.click();
      await nativeRow.click();
      await expect(reader).toHaveTitle(new RegExp(title));
    }

    await more.last().click();
    await share.click();
    await dialog.getByRole("radio", { name: copy("docs.create.private"), exact: true }).click();
    await dialog.locator('button[type="submit"]').press("Enter");
    await expect(dialog).toBeHidden();
    if (!arabic) {
      // Not by the path above the doc: the reader's page may know already that the doc is closed, and has none then.
      await reader.goBack();
      await privateTab.click();
      await expect(reader).toHaveURL(/\?type=private$/);
      await expect(nativeRow).toHaveCount(0);
    }
    await reader.goto(webPath);
    await expect(reader.getByRole("heading", { name: copy("docs.doc_unavailable"), exact: true })).toBeVisible();
    await reader.goto(directory);
    await expect(reader.getByText(copy("docs.empty.filtered"), { exact: true })).toBeVisible();
    expect((await reader.request.get(`${root}pages/${id}/live-access/?action=view`)).status()).toBe(404);
  } finally {
    const archived = await owner.request.post(library + id + "/archive/", { headers });
    expect(archived.ok()).toBe(true);
    expect((await owner.request.delete(library + id + "/", { headers })).status()).toBe(204);
  }
});
