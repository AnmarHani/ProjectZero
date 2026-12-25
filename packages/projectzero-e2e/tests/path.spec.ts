// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import {
  button,
  copy,
  expect,
  language,
  newWorkItem,
  peopleMenu,
  pickAudience,
  screen,
  size,
  space,
  submitPassword,
  test,
} from "./helpers.js";

test("invite, register, draft a work item and deactivate the account", async ({ visit }) => {
  const admin = await visit("admin");
  const arabic = language() === "ar";
  const id = Date.now().toString(36);
  const name = "River " + id;
  const email = `river-${id}@e2e.example.com`;
  const manager = "Manager " + language().toUpperCase();
  const team = arabic ? "فريق الأرز" : "Cedar team";
  const title = `Repair printer ${id}`;
  const answer = "The printer on floor 2 is broken.";

  await admin.goto(space + "/settings/members/");
  await expect(button(admin, "people.invite.open")).toBeVisible();
  await screen(admin, "people");
  await button(admin, "people.invite.open").click();
  const dialog = admin.getByRole("dialog").last();
  await dialog.locator("textarea").fill(email);
  await pickAudience(admin, manager);
  await pickAudience(admin, team, 1);
  await button(dialog, "people.invite.add_role").click();
  await dialog.getByText(copy("roles.place"), { exact: true }).click();
  await admin.getByRole("option").filter({ hasText: "Orchard" }).click();
  await dialog.getByText(copy("access.grants.choose_role"), { exact: true }).click();
  await admin
    .getByRole("option")
    .filter({ hasText: arabic ? "محرّر" : "Editor" })
    .click();
  await dialog.getByText(copy("people.invite.language_default"), { exact: true }).click();
  await admin.getByRole("option", { name: arabic ? "العربية" : "English" }).click();
  await screen(admin, "invitation");
  const invitation = admin.waitForResponse(
    (response) => response.url().endsWith("/invitations/") && response.request().method() === "POST"
  );
  await dialog.getByRole("button", { name: /Send invitation|إرسال/ }).click();
  const response = await invitation;
  expect(response.ok()).toBe(true);
  const [{ link }] = (await response.json()) as { link: string }[];
  expect(new URL(link).origin).toBe(new URL(admin.url()).origin);
  await expect(button(dialog, "people.links.done")).toBeVisible();
  await screen(admin, "invitation-link");
  await button(dialog, "people.links.done").click();

  const invited = await visit();
  await invited.goto(link);
  await submitPassword(invited, email, name);
  if (size(invited) === "phone") {
    const sidebar = invited.locator("#main-sidebar");
    const toggle = 'button[aria-controls="main-sidebar"]';
    const opener = invited.locator(`#main-sidebar ~ main ${toggle}`).first();
    await expect(sidebar).toHaveAttribute("aria-hidden", "true");
    await opener.press("Enter");
    const close = sidebar.locator(toggle).first();
    await expect(close).toBeFocused();
    await screen(invited, "navigation");
    await close.press("Escape");
    await expect(sidebar).toHaveAttribute("aria-hidden", "true");
    await expect(opener).toBeFocused();
  }
  // The server can accept an invitation even if it has to skip an individual assignment.
  const members = await admin.request.get("/api/workspaces/cedar/members/?include_inactive=1");
  expect(members.ok()).toBe(true);
  const directory = (await members.json()) as { member: { email: string }; pz: unknown }[];
  expect(directory.find((row) => row.member.email === email)?.pz).toMatchObject({
    manager: { display_name: manager },
    teams: [{ label: team }],
  });
  const projects = await invited.request.get("/api/workspaces/cedar/projects/");
  expect(projects.ok()).toBe(true);
  const mine = (await projects.json()) as { name: string; id: string }[];
  expect(mine.map((project) => project.name)).toEqual(["Orchard"]);
  await invited.goto(space + "/projects/" + mine[0].id + "/issues/");
  // A phone renders only the first few rows of the virtualized project list.
  await expect(invited.locator('a[href*="/browse/ORC-"]').first()).toBeVisible();
  await expect(invited.getByText("Nursery")).toHaveCount(0);
  await screen(invited, "project-work-items");

  await newWorkItem(invited).click();
  const form = invited.getByRole("dialog").filter({ has: invited.locator('input[name="name"]') });
  await form.getByPlaceholder(arabic ? "العنوان" : "Title", { exact: true }).fill(title);
  await button(form, "ai.from_title").click();
  await button(invited, "ai.write").click();
  await expect(invited.getByRole("group", { name: copy("ai.answer") })).toContainText(answer);
  await expect(button(invited, "ai.insert")).toBeEnabled();
  const description = form.locator('[contenteditable="true"]').first();
  await expect(description).not.toContainText(answer);
  await screen(invited, "review-ai");
  await button(invited, "ai.insert").click();
  await expect(description).toContainText(answer);
  await screen(invited, "new-work-item");
  const creation = invited.waitForResponse(
    (r) => r.request().method() === "POST" && /\/(issues|work-items)\/$/.test(r.url())
  );
  await form.locator('button[type="submit"]').last().click();
  const saved = await creation;
  expect(saved.ok()).toBe(true);
  const { sequence_id } = (await saved.json()) as { sequence_id: number };
  expect(sequence_id).toBeGreaterThan(4);
  expect(saved.request().postDataJSON().description_html).toContain(answer);
  await expect(invited.getByText(title, { exact: true }).first()).toBeVisible();

  await peopleMenu(admin, name, "people.deactivate.do");
  const deactivate = button(admin.getByRole("alertdialog"), "people.deactivate.do");
  await expect(deactivate).toBeEnabled();
  await screen(admin, "deactivate");
  const revoke = admin.waitForResponse((r) => r.url().endsWith("/deactivate/") && r.request().method() === "POST");
  await deactivate.click();
  expect((await revoke).ok()).toBe(true);
  await invited.goto(space + "/browse/ORC-" + sequence_id + "/");
  await expect(invited.locator('input[type="email"]')).toBeVisible();
  await screen(invited, "signed-out");
});
