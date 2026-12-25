// SPDX-License-Identifier: AGPL-3.0-only

import { copy, expect, screen, space, test, writing } from "./helpers.js";

type Kind = { kind: string; label: string; state: string | null };

test("a notice that the organization requires by email cannot be switched off by a person", async ({ visit }, info) => {
  test.skip(info.project.name !== "chromium-desktop");
  const admin = await visit("admin");
  const url = "/api/pz/settings/email/kinds/";
  const { groups } = (await (await admin.request.get(url)).json()) as { groups: { kinds: Kind[] }[] };
  const kind = groups.flatMap(({ kinds }) => kinds).find(({ state }) => state === "optional")!;

  const member = await visit("member");
  const preferences = "/settings/profile/notifications/";
  const ownSwitch = member.getByRole("switch", { name: kind.label, exact: true });
  await member.goto(preferences);
  await expect(ownSwitch).toBeEnabled();
  await expect(ownSwitch).toBeChecked();

  try {
    await admin.goto(space + "/settings/email/?tab=notices");
    const rule = admin.getByRole("radiogroup", { name: kind.label, exact: true });
    await rule.getByRole("radio", { name: copy("email.rules.required"), exact: true }).click();
    await expect(rule.getByRole("radio", { name: copy("email.rules.required"), exact: true })).toBeChecked();
    await screen(admin, "email-rules");

    await member.reload();
    await expect(ownSwitch).toBeDisabled();
    await expect(ownSwitch).toBeChecked();
    await expect(member.getByRole("listitem").filter({ has: ownSwitch })).toContainText(
      copy("request-notices.required")
    );
    await screen(member, "notice-preferences");
    // Not by another way either.
    const refused = await member.request.put("/api/pz/me/notification-preferences/", {
      headers: await writing(member),
      data: { results: [{ kind: kind.kind, email: false }] },
    });
    expect(refused.status()).toBe(422);
  } finally {
    const data = { results: [{ kind: kind.kind, state: "optional" }] };
    const restored = await admin.request.put(url, { headers: await writing(admin), data });
    expect(restored.ok()).toBe(true);
  }
});
