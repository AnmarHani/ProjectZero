import { button, copy, expect, space, test } from "./helpers.js";

test("an admin limits what the organization asks AI in a day, and lifts the limit again", async ({ visit }) => {
  const page = await visit("admin");
  await page.goto(`${space}/settings/ai/?tab=limits`);
  const group = page.getByRole("group", { name: copy("ai-settings.organization_daily"), exact: true });
  const field = group.getByRole("textbox");
  const unlimited = group.getByRole("checkbox");
  const save = button(page, "ai-settings.limits.save");
  await expect(unlimited).toBeChecked();
  await expect(field).toBeDisabled();
  await expect(save).toBeDisabled();

  await unlimited.press("Space");
  await expect(save).toBeDisabled();
  await field.fill("250");
  await save.press("Enter");
  await expect(page.getByText(copy("ai-settings.limits.saved"))).toBeVisible();
  await page.reload();
  await expect(field).toHaveValue("250");

  await unlimited.press("Space");
  await save.press("Enter");
  await expect(page.getByText(copy("ai-settings.limits.saved"))).toBeVisible();
  await page.reload();
  await expect(unlimited).toBeChecked();
});
