// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

type Label = { id: string; name: string; from: { kind: string; label: string } | null };
const projects = `/api/workspaces${space}/projects/`;
const shared = "/api/pz/labels/";

const row = (page: Page, name: string) =>
  page.getByRole("listitem").filter({ has: page.getByText(name, { exact: true }) });
const open = async (page: Page, path: string, theme: "light" | "dark") => {
  await page.emulateMedia({ colorScheme: theme });
  await page.goto(space + "/settings/" + path);
  await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
};

const writeHeaders = async (page: Page) => {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
};

test("organization and department labels appear read-only above local labels, with one deletion warning", async ({
  visit,
}, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(200_000);
  const admin = await visit("admin");
  const lead = await visit("department");
  const maintainer = await visit("member");
  const suffix = randomUUID().slice(0, 6);
  const orgName = "Priority " + suffix;
  const deptName = "Shipping " + suffix;
  const edited = "Dispatch " + suffix;
  const localName = "Local " + suffix;
  const [headers, adminHeaders] = await Promise.all([writeHeaders(lead), writeHeaders(admin)]);
  const { id: person } = await (await maintainer.request.get("/api/users/me/")).json();
  const { results } = (await (await lead.request.get("/api/pz/departments/")).json()) as {
    results: { id: string; code: string }[];
  };
  const department = results.find((candidate) => candidate.code === "OPS")!.id;
  const post = async (url: string, data: object) => {
    const response = await lead.request.post(url, { headers, data });
    expect(response.ok(), url + " " + (await response.text())).toBe(true);
    return (await response.json()) as { id: string };
  };
  const { id: project } = await post(projects, {
    name: "Shipping " + suffix,
    identifier: "SH" + suffix.toUpperCase(),
    department,
  });
  const base = projects + project + "/";
  const cleanup: Array<{ id: string; page: Page }> = [];
  const shot = async (page: Page, name: string) => {
    await screen(page, name);
    await page.screenshot({ path: info.outputPath(name + ".png"), animations: "disabled" });
  };
  const add = async (page: Page, name: string, arabic: string) => {
    await button(page, "labels.add").click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel(copy("common.name.en")).fill(name);
    await dialog.getByLabel(copy("common.name.ar")).fill(arabic);
    await dialog.getByRole("button", { name: "#0693e3" }).click();
    const [saved] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === shared && r.request().method() === "POST"),
      button(dialog, "labels.add").click(),
    ]);
    expect(saved.status(), await saved.text()).toBe(201);
    const { id } = await saved.json();
    cleanup.push({ id, page });
    await expect(row(page, name)).toContainText(arabic);
  };

  try {
    const place = { project };
    const { roles } = (await (
      await lead.request.get("/api/pz/grants/", { params: { place: JSON.stringify(place) } })
    ).json()) as { roles: { key: string; id: string }[] };
    const role = roles.find((r) => r.key === "maintainer")!.id;
    await post("/api/pz/grants/", { place, role, audience: [{ kind: "person", id: person }] });
    await post(base + "issue-labels/", { name: localName, color: "#654321" });

    await open(admin, "labels/", "light");
    await add(admin, orgName, "أولوية " + suffix);
    await shot(admin, "labels-organization");

    await open(lead, `departments/${department}/labels`, "dark");
    await add(lead, deptName, "الشحن " + suffix);
    await button(row(lead, deptName), "labels.edit").click();
    const dialog = lead.getByRole("dialog");
    await dialog.getByLabel(copy("common.name.en")).fill(edited);
    await shot(lead, "labels-edit");
    await button(dialog, "labels.save").click();
    await expect(row(lead, edited)).toBeVisible();
    await shot(lead, "labels-department");

    const copies = (await (await lead.request.get(base + "issue-labels/")).json()) as Label[];
    const inherited = copies.find((item) => item.name === orgName)!;
    const departmentCopy = copies.find((item) => item.name === edited)!;
    expect(inherited.from?.kind).toBe("organization");
    expect(departmentCopy.from?.kind).toBe("department");
    await post(base + "issues/", { name: "Shipment " + suffix, label_ids: [inherited.id] });
    await open(maintainer, `projects/${project}/labels/`, ar ? "dark" : "light");
    const local = maintainer.getByText(localName, { exact: true });
    await expect(local).toBeVisible();
    await Promise.all(
      [orgName, edited].map(async (name) => {
        const label = maintainer.getByText(name, { exact: true });
        await expect(label).toBeVisible();
        const inheritedRow = label.locator("../../..");
        await expect(inheritedRow.getByRole("button")).toHaveCount(0);
        await expect(inheritedRow).toContainText(copy("labels.from").replace("{place}", "").trim());
        expect((await label.boundingBox())!.y).toBeLessThan((await local.boundingBox())!.y);
      })
    );
    await expect(local.locator("../../../..").locator("button").first()).toBeAttached();
    await shot(maintainer, "labels-project");
    await admin.reload();
    const target = row(admin, orgName);
    await expect(target).toContainText(ar ? "عنصر عمل واحد" : "1 work item");
    await button(target, "labels.delete").click();
    const confirm = admin.getByRole("alertdialog");
    await expect(confirm).toContainText(ar ? "عنصر عمل واحد" : "1 work item will lose this label.");
    await shot(admin, "labels-delete");
    await button(confirm, "labels.remove").click();
    await expect(target).toHaveCount(0);
    await expect(confirm).toBeHidden();
    cleanup.shift();
  } finally {
    await Promise.all(
      cleanup.map(({ id, page }) =>
        page.request.delete(shared + id + "/?force=1", { headers: page === admin ? adminHeaders : headers })
      )
    );
    await lead.request.delete(base, { headers });
  }
});
