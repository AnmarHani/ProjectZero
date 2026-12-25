// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { askQuestion, button, copy, expect, language, screen, space, test, widgetSource } from "./helpers.js";

const dashboards = "/api/pz/dashboards/";
const calendar = "/api/pz/meetings/calendar/";
type Availability = { error: unknown; groups: { key: string; label: string }[]; report_note: string };

const responseFor = (page: Page, path: string) =>
  page.waitForResponse(
    (response) => new URL(response.url()).pathname === path && response.request().method() === "POST"
  );

async function actor(page: Page) {
  const responses = await Promise.all([page.request.get("/api/users/me/"), page.request.get("/auth/get-csrf-token/")]);
  expect(responses.every((response) => response.ok())).toBe(true);
  const [{ id }, { csrf_token }] = (await Promise.all(responses.map((response) => response.json()))) as [
    { id: string },
    { csrf_token: string },
  ];
  return { id, headers: { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin } };
}

test("weekly availability shows the viewer and directly shared calendars and drops a revoked calendar", async ({
  visit,
}, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  const viewer = await visit("manager");
  const owner = await visit("viewer");
  const [reader, host] = await Promise.all([actor(viewer), actor(owner)]);
  const share = `/api/pz/meetings/shares/${reader.id}/`;
  const start = new Date();
  const end = new Date(start.getTime() + 30 * 60_000);
  const sharing = await owner.request.get(calendar, {
    params: { start: start.toISOString(), end: end.toISOString() },
  });
  expect(sharing.ok()).toBe(true);
  const { shared_with } = (await sharing.json()) as { shared_with: { id: string }[] };
  const originallyShared = shared_with.some(({ id }) => id === reader.id);
  let isShared = originallyShared;
  const setShare = async (grant: boolean) => {
    const response = grant
      ? await owner.request.put(share, { headers: host.headers })
      : await owner.request.delete(share, { headers: host.headers });
    expect(response.status()).toBe(204);
    isShared = grant;
  };

  const appointment = randomUUID();
  const suffix = appointment.slice(0, 8);
  const meetingTitle = (ar ? "اجتماع خاص " : "Private appointment ") + suffix;
  const reportTitle = (ar ? "التفرغ الأسبوعي " : "Weekly availability ") + suffix;
  const question = copy("dashboards.presets.availability.question");
  let madeAppointment = false;
  let dashboardUrl: string | undefined;
  try {
    const meeting = await owner.request.post(calendar, {
      headers: host.headers,
      data: {
        id: appointment,
        title: meetingTitle,
        starts_at: start.toISOString(),
        ends_at: end.toISOString(),
        place: "Calendar fixture",
        attendee_ids: [],
      },
    });
    expect(meeting.status(), await meeting.text()).toBe(201);
    madeAppointment = true;
    if (!isShared) await setShare(true);

    const created = await viewer.request.post(dashboards, {
      headers: reader.headers,
      data: { name: { en: reportTitle, ar: reportTitle } },
    });
    expect(created.status(), await created.text()).toBe(201);
    const { id } = (await created.json()) as { id: string };
    dashboardUrl = dashboards + id + "/";
    const reportPage = `${space}/dashboards/${id}/`;
    await viewer.goto(reportPage);
    await button(viewer, "dashboards.page.edit").first().click();
    const editor = await askQuestion(viewer, "availability");
    await expect(widgetSource(editor, "availability")).toBeVisible();
    const [saved] = await Promise.all([
      responseFor(viewer, dashboardUrl + "cards/"),
      button(editor, "dashboards.editor.save").click(),
    ]);
    expect(saved.status(), await saved.text()).toBe(201);
    const card = (await saved.json()) as { id: string };
    expect(card).toMatchObject({
      kind: "table",
      title: question,
      spec: {
        source: "availability",
        group_by: { key: "calendar_id" },
        measures: [
          { fn: "sum", key: "free_hours" },
          { fn: "sum", key: "open_assignments" },
        ],
      },
    });
    await expect(editor).toBeHidden();
    const cardUrl = dashboardUrl + "cards/" + card.id + "/";
    const [loaded] = await Promise.all([responseFor(viewer, cardUrl + "data/"), viewer.goto(reportPage)]);
    expect(loaded.ok()).toBe(true);
    expect(loaded.request().postDataJSON()).toEqual({ filters: {} });
    const initial = (await loaded.json()) as Availability;
    expect(initial.error).toBeNull();
    expect(initial.groups.map(({ key }) => key)).toEqual(expect.arrayContaining([reader.id, host.id]));
    expect(initial.report_note.match(/\d{4}-\d{2}-\d{2}/g)).toHaveLength(2);
    expect(JSON.stringify(initial)).not.toContain(meetingTitle);
    const callerName = initial.groups.find(({ key }) => key === reader.id)!.label;
    const sharedName = initial.groups.find(({ key }) => key === host.id)!.label;
    const widget = viewer.getByRole("region", { name: question, exact: true });
    const callerRow = widget.getByRole("row").filter({ hasText: callerName });
    const sharedRow = widget.getByRole("row").filter({ hasText: sharedName });
    await expect(callerRow).toBeVisible();
    await expect(sharedRow).toBeVisible();
    await expect(widget.getByText(initial.report_note, { exact: true })).toBeVisible();
    await expect(widget.getByText(meetingTitle, { exact: true })).toHaveCount(0);
    await screen(viewer, "dashboard-weekly-availability");
    await viewer.screenshot({ path: info.outputPath("dashboard-weekly-availability.png"), animations: "disabled" });

    await setShare(false);
    await widget
      .getByRole("button", { name: copy("dashboards.card.menu").replace("{name}", question), exact: true })
      .click();
    const [refreshed] = await Promise.all([
      responseFor(viewer, cardUrl + "data/"),
      viewer.getByRole("menuitem", { name: copy("dashboards.display.refresh"), exact: true }).click(),
    ]);
    expect(refreshed.ok()).toBe(true);
    expect(refreshed.request().postDataJSON()).toEqual({ filters: {}, refresh: true });
    const updated = (await refreshed.json()) as Availability;
    expect(updated.error).toBeNull();
    expect(updated.groups.map(({ key }) => key)).toContain(reader.id);
    expect(updated.groups.map(({ key }) => key)).not.toContain(host.id);
    await expect(callerRow).toBeVisible();
    await expect(sharedRow).toHaveCount(0);
    const [dashboardRefresh] = await Promise.all([
      responseFor(viewer, cardUrl + "data/"),
      viewer.getByRole("button", { name: copy("dashboards.page.refresh") }).click(),
    ]);
    expect(dashboardRefresh.ok()).toBe(true);
    expect(dashboardRefresh.request().postDataJSON()).toEqual({ filters: {}, refresh: true });
    expect(((await dashboardRefresh.json()) as Availability).groups.map(({ key }) => key)).not.toContain(host.id);
    const exported = await viewer.request.get(cardUrl + "data.csv");
    expect(exported.ok()).toBe(true);
    const csv = await exported.text();
    expect(csv).toContain(updated.report_note);
    expect(csv).toContain(callerName);
    expect(csv).not.toContain(sharedName);
    expect(csv).not.toContain(meetingTitle);
  } finally {
    const deleted = await Promise.all([
      madeAppointment && owner.request.delete(calendar + appointment + "/", { headers: host.headers }),
      dashboardUrl && viewer.request.delete(dashboardUrl, { headers: reader.headers }),
      originallyShared !== isShared && setShare(originallyShared),
    ] as const);
    expect(deleted[0] ? deleted[0].status() : 204).toBe(204);
    expect(deleted[1] ? deleted[1].status() : 204).toBe(204);
  }
});
