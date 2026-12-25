// SPDX-License-Identifier: AGPL-3.0-only

import { copy, expect, screen, space, test, writing } from "./helpers.js";

const hours = (minutes: number) => String(Math.round(minutes / 6) / 10);

test("the workload shows how full a person's day is, and other people only to whoever manages them", async ({
  visit,
}, info) => {
  test.skip(info.project.name !== "chromium-desktop");
  const page = await visit("manager");
  const headers = await writing(page);
  const projectsUrl = `/api/workspaces${space}/projects/`;
  const projects = (await (await page.request.get(projectsUrl)).json()) as { id: string; identifier: string }[];
  const { id } = projects.find(({ identifier }) => identifier === "ORC")!;
  const member = await visit("member");
  const person = (await (await member.request.get("/api/users/me/")).json()) as { id: string; display_name: string };

  type Cell = { date: string; available: number; planned: number; other: number };
  const cells = async () => {
    const answer = await page.request.get(`/api/pz/workload/?by=day&period=0&place=project:${id}&page=0`);
    const { people } = (await answer.json()) as { people: { person: { id: string }; cells: Cell[] }[] };
    return people.find((row) => row.person.id === person.id)!.cells;
  };
  // All of it on one working day, so that the hours do not depend on the day of the test.
  const before = (await cells()).find(({ available }) => available > 0)!;
  const name = "Count the crates " + Date.now().toString(36);
  const created = await page.request.post(`${projectsUrl}${id}/issues/`, {
    headers,
    data: { name, assignee_ids: [person.id], start_date: before.date, target_date: before.date },
  });
  expect(created.status()).toBe(201);
  const item = (await created.json()) as { id: string };

  try {
    const estimate = await page.request.put(`/api/pz/items/${item.id}/effort/`, { headers, data: { minutes: 180 } });
    expect(estimate.ok()).toBe(true);
    const planned = copy("workload.cell.of")
      .replace("{planned}", hours(before.planned + before.other + 180))
      .replace("{available}", hours(before.available));

    await page.goto(`${space}/projects/${id}/issues/`);
    await page.getByRole("tab", { name: copy("workload.title"), exact: true }).click();
    const row = page.getByRole("row").filter({ has: page.getByRole("rowheader", { name: person.display_name }) });
    const day = row.getByRole("button", { name: planned });
    await expect(day).toBeVisible();
    await day.press("Enter");
    await expect(page.getByText(name, { exact: true }).first()).toBeVisible();
    await screen(page, "workload");

    await member.goto(`${space}/projects/${id}/issues/?show=workload`);
    await expect(member.getByRole("rowheader")).toHaveCount(1);
    await expect(member.getByRole("rowheader")).toContainText(person.display_name);
    await expect(member.getByText(copy("workload.only_you"), { exact: true })).toBeVisible();
  } finally {
    await page.request.delete(`${projectsUrl}${id}/issues/${item.id}/`, { headers });
  }
});
