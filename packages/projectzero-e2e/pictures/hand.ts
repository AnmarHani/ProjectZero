// SPDX-License-Identifier: AGPL-3.0-only

// One thing after the other, as a person would do it.
// oxlint-disable no-await-in-loop

import type { Locator, Page } from "playwright-core";

/** A pointer that can be seen in a recording, and moves the way a hand does. */
export class Hand {
  private page: Page;
  private at = { x: 640, y: 420 };

  constructor(page: Page) {
    this.page = page;
  }

  async appear() {
    await this.page.evaluate(({ x, y }) => {
      const pointer = document.createElement("div");
      pointer.id = "recorded-pointer";
      pointer.innerHTML =
        '<svg width="26" height="26" viewBox="0 0 26 26"><path d="M4 2l17 10.2-7.6 1.6L9.2 21z" fill="#12302f" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"/></svg>';
      pointer.style.cssText = `position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;translate:${x}px ${y}px;`;
      const ring = document.createElement("div");
      ring.style.cssText =
        "position:absolute;left:-15px;top:-16px;width:38px;height:38px;border-radius:50%;background:#f0a92e;opacity:0;scale:.4;z-index:-1;";
      pointer.append(ring);
      // In a dialog of the browser itself only what is in front of it can be seen.
      document.documentElement.append(pointer);
      addEventListener(
        "mousemove",
        (event) => (pointer.style.translate = `${event.clientX}px ${event.clientY}px`),
        true
      );
      addEventListener(
        "mousedown",
        () =>
          ring.animate(
            [
              { opacity: 0.55, scale: 0.4 },
              { opacity: 0, scale: 1.25 },
            ],
            450
          ),
        true
      );
    }, this.at);
  }

  async to(target: Locator, along = 0.5, down = 0.5) {
    await target.scrollIntoViewIfNeeded();
    const box = await target.boundingBox();
    if (!box) throw new Error("Nothing to point at");
    await this.move(box.x + box.width * along, box.y + box.height * down);
  }

  async move(x: number, y: number) {
    const from = this.at;
    const steps = Math.max(12, Math.min(34, Math.round(Math.hypot(x - from.x, y - from.y) / 22)));
    for (let step = 1; step <= steps; step++) {
      const eased = (1 - Math.cos((Math.PI * step) / steps)) / 2;
      await this.page.mouse.move(from.x + (x - from.x) * eased, from.y + (y - from.y) * eased);
      await this.page.waitForTimeout(16);
    }
    this.at = { x, y };
  }

  async click(target: Locator, along?: number, down?: number) {
    await this.to(target, along, down);
    await this.page.waitForTimeout(180);
    await this.page.mouse.down();
    await this.page.waitForTimeout(60);
    await this.page.mouse.up();
    await this.page.waitForTimeout(650);
  }

  /** The right mouse button, for the menu of what is there. */
  async ask(target: Locator, along?: number, down?: number) {
    await this.to(target, along, down);
    await this.page.waitForTimeout(180);
    await this.page.mouse.click(this.at.x, this.at.y, { button: "right", delay: 60 });
    await this.page.waitForTimeout(700);
  }

  async write(text: string) {
    await this.page.keyboard.type(text, { delay: 55 });
    await this.page.waitForTimeout(500);
  }

  async drag(target: Locator, by: { x: number; y: number }, along = 0.5) {
    await this.to(target, along);
    await this.page.mouse.down();
    await this.page.waitForTimeout(200);
    await this.move(this.at.x + by.x, this.at.y + by.y);
    await this.page.waitForTimeout(300);
    await this.page.mouse.up();
    await this.page.waitForTimeout(900);
  }

  rest = (milliseconds = 1200) => this.page.waitForTimeout(milliseconds);
}
