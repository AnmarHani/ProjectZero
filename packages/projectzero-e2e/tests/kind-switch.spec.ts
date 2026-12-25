// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, expect, space, test } from "./helpers.js";

test("managers can turn projects into lists and back in General settings", async ({ visit }, info) => {
  const page = await visit("admin");
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const endpoint = `/api/workspaces${space}/projects/`;
  const suffix = randomUUID().slice(0, 6).toUpperCase();
  const created = await page.request.post(endpoint, {
    headers,
    data: { name: "Routines " + suffix, identifier: "RL" + suffix },
  });
  expect(created.status(), await created.text()).toBe(201);
  const { id } = (await created.json()) as { id: string };
  const address = endpoint + id + "/";
  try {
    await page.goto(`${space}/settings/projects/${id}/`);
    const convert = async (kind: "list" | "project") => {
      const trigger = button(page, "places.kindChange.to_" + kind);
      await trigger.scrollIntoViewIfNeeded();
      await page.screenshot({ path: info.outputPath(`convert-to-${kind}.png`) });
      const [changed] = await Promise.all([
        page.waitForResponse((res) => new URL(res.url()).pathname === `/api/pz/projects/${id}/kind/`),
        trigger.click(),
      ]);
      expect(changed.status(), await changed.text()).toBe(200);
      await expect(button(page, "places.kindChange.to_" + (kind === "project" ? "list" : "project"))).toBeEnabled();
      const project = await (await page.request.get(address)).json();
      expect(project).toMatchObject({ cycle_view: kind === "project", module_view: kind === "project" });
    };
    await convert("list");
    await convert("project");
  } finally {
    const removed = await page.request.delete(address, { headers });
    expect(removed.status(), await removed.text()).toBe(204);
  }
});
