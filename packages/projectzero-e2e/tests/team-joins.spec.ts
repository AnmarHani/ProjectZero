// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, copy, expect, screen, space, test } from "./helpers.js";

test("a team can accept a request and issue a one-time invite without naming the team before sign-in", async ({
  visit,
}, info) => {
  test.setTimeout(210_000);
  const admin = await visit("admin");
  const member = await visit("member");
  const visitor = await visit();
  const { display_name: person } = (await (await member.request.get("/api/users/me/")).json()) as {
    display_name: string;
  };
  const { csrf_token } = (await (await admin.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(admin.url()).origin };
  const settings = "/api/pz/settings/sign-in/google/";
  const { allowed_domains } = (await (await admin.request.get(settings)).json()) as { allowed_domains: string[] };
  const name = "Support " + randomUUID().slice(0, 6);
  const create = await admin.request.post("/api/pz/teams/", { headers, data: { name: { en: name }, can_ask: true } });
  expect(create.status(), await create.text()).toBe(201);
  const { id } = (await create.json()) as { id: string };
  const page = space + "/teams/" + id;
  try {
    expect((await admin.request.put(settings, { headers, data: { allowed_domains: ["e2e.example.com"] } })).ok()).toBe(
      true
    );
    await member.goto(space + "/teams");
    await member.getByRole("button", { name: copy("teams.joinable.ask_for").replace("{name}", name) }).click();
    await expect(member.getByRole("region", { name: copy("teams.waiting.title") })).toContainText(name);
    await admin.goto(page);
    await expect(admin.getByText(copy("teams.page.no_lead_organization"))).toBeVisible();
    const approve = admin.getByRole("button", { name: copy("teams.requests.approve_for").replace("{name}", person) });
    await expect(approve).toBeVisible();
    await screen(admin, "team-requests");
    await admin.screenshot({ path: info.outputPath("team-requests.png") });
    await approve.click();
    await expect(admin.getByText(copy("teams.requests.empty"))).toBeVisible();
    await member.emulateMedia({ colorScheme: "dark" });
    await member.goto(page);
    await expect(member.getByRole("heading", { name, exact: true })).toBeVisible();
    await expect(member.getByText(copy("teams.no_roles"))).toBeVisible();
    await expect(button(member, "teams.link.create")).toHaveCount(0);
    await screen(member, "team-member");
    await member.screenshot({ path: info.outputPath("team-member.png") });
    await button(admin, "teams.link.create").click();
    const address = admin.getByLabel(copy("teams.link.address"), { exact: true });
    await expect(address).toBeVisible();
    const path = new URL(await address.inputValue()).pathname;
    await visitor.goto(path);
    await expect(visitor.getByText(copy("teams.join.sign_in"))).toBeVisible();
    await expect(visitor.getByText(name)).toHaveCount(0);
    await expect(visitor.getByText(person)).toHaveCount(0);
    await screen(visitor, "team-sign-in");
    await visitor.screenshot({ path: info.outputPath("team-sign-in.png") });
    await admin.reload();
    await expect(button(admin, "teams.link.end")).toBeVisible();
    await expect(address).toHaveCount(0);
    await button(admin, "teams.link.end").click();
    await expect(button(admin, "teams.link.create")).toBeVisible();
    await visitor.reload();
    await expect(visitor.getByText(copy("teams.join.sign_in"))).toBeVisible();
    await expect(visitor.getByText(name)).toHaveCount(0);
    await member.goto(path);
    await expect(member.getByText(copy("teams.join.gone"))).toBeVisible();
  } finally {
    await admin.request.put(settings, { headers, data: { allowed_domains } });
    expect((await admin.request.delete("/api/pz/teams/" + id + "/", { headers })).status()).toBe(204);
  }
});
