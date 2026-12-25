// SPDX-License-Identifier: AGPL-3.0-only

// node --test packages/tailwind-config/projectzero/logical-properties.test.js

import assert from "node:assert/strict";
import { test } from "node:test";
import postcss from "postcss";
import logicalProperties from "./logical-properties.js";

const run = (css) => postcss([logicalProperties()]).process(css, { from: undefined });

const PAIRS = {
  "margin-left: 1px": "margin-inline-start: 1px",
  "margin-right: auto !important": "margin-inline-end: auto !important",
  "padding-left: 1px": "padding-inline-start: 1px",
  "scroll-padding-right: 1px": "scroll-padding-inline-end: 1px",
  "border-left: 1px solid red": "border-inline-start: 1px solid red",
  "border-right-width: 1px": "border-inline-end-width: 1px",
  "border-left-color: red": "border-inline-start-color: red",
  "border-right-style: solid": "border-inline-end-style: solid",
  "border-top-left-radius: 1px": "border-start-start-radius: 1px",
  "border-top-right-radius: 1px": "border-start-end-radius: 1px",
  "border-bottom-left-radius: 1px": "border-end-start-radius: 1px",
  "border-bottom-right-radius: 1px": "border-end-end-radius: 1px",
  "left: -1px": "inset-inline-start: -1px",
  "right: calc(100% - 6px)": "inset-inline-end: calc(100% - 6px)",
  "text-align: left": "text-align: var(--pz-start, start)",
  "text-align: end": "text-align: var(--pz-end, end)",
  "float: left": "float: inline-start",
  "clear: right": "clear: inline-end",
  "margin: 1px 2px 3px 4px !important": "margin-block: 1px 3px !important; margin-inline: 4px 2px !important",
  "padding: var(--a) calc(1px + 2px) 0 0": "padding-block: var(--a) 0; padding-inline: 0 calc(1px + 2px)",
  "inset: 1px 2px 3px 4px": "inset-block: 1px 3px; inset-inline: 4px 2px",
  "border-width: 1px 2px 3px 4px": "border-block-width: 1px 3px; border-inline-width: 4px 2px",
};

for (const [input, output] of Object.entries(PAIRS)) {
  test(input, async () => {
    const once = await run(`a { ${input} }`);
    assert.equal(once.css, `a { ${output} }`);
    assert.equal((await run(once.css)).css, once.css, "a second run changes nothing");
  });
}

const UNCHANGED = [
  "a { left: 50% }",
  "a { right: calc(1 / 2 * 100%) }",
  "a { left: calc(var(--active-tab-left) + 0.5rem) }",
  "a { margin: 1px 2px 3px }",
  "a { text-align: center }",
  "a { transform: translateX(-50%) }",
  "a { --left: left }",
  '[dir="ltr"] a { margin-left: 1px }',
  "a:where([dir=rtl], [dir=rtl] *) { left: 0 }",
  "a:where(:dir(rtl)) { left: 0 }",
  "[data-side=left] { right: -3px }",
  '[dir="rtl"] { a { text-align: left } }',
];

for (const css of UNCHANGED) {
  test(`unchanged: ${css}`, async () => {
    const result = await run(css);
    assert.equal(result.css, css);
    assert.deepEqual(result.warnings(), []);
  });
}

test("four corners are unchanged and reported", async () => {
  const css = "a { border-radius: 1px 2px 3px 4px }";
  const result = await run(css);
  assert.equal(result.css, css);
  assert.match(result.warnings()[0].text, /four corners/);
});
