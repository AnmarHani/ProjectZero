import { expect, test } from "@playwright/test";

test("a page runs our files and wasm, but no script made from text", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator('input[type="email"]')).toBeVisible();
  const ran = await page.evaluate(async () => {
    const script = document.createElement("script");
    script.textContent = "window.typed = true";
    document.head.append(script);
    // An empty module of WebAssembly, as the PDF library loads one.
    const wasm = await WebAssembly.instantiate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0])).then(() => true);
    // Playwright may run text itself, so the page has to try it in a later turn.
    const evaluated = await new Promise((resolve) => {
      document.addEventListener("securitypolicyviolation", (event) => event.blockedURI === "eval" && resolve(false));
      setTimeout("window.evaluated = true");
      setTimeout(() => resolve("evaluated" in window), 500);
    });
    return { typed: "typed" in window, wasm, evaluated };
  });
  expect(ran).toEqual({ typed: false, wasm: true, evaluated: false });
});
