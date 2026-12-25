// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { scriptsToFiles } from "./scripts-to-files";

const move = (html: string) => {
  const files = new Map<string, string>();
  return { html: scriptsToFiles(html, (name, script) => files.set(name, script)), files };
};

test("every script in the page becomes a file, in the same order", () => {
  const { html, files } = move(
    `<link href="/admin/assets/a.js"><script>one()</script><script type="module" async="">import "/x.js";</script>` +
      `<script src="/admin/assets/b.js"></script>`
  );
  assert.deepEqual([...files.values()], ["one()", 'import "/x.js";']);
  const [one, two] = files.keys();
  assert.equal(
    html,
    `<link href="/admin/assets/a.js"><script src="/admin/assets/${one}"></script>` +
      `<script type="module" src="/admin/assets/${two}"></script><script src="/admin/assets/b.js"></script>`
  );
});

test("a page without files of its own is a mistake", () => {
  assert.throws(() => move("<script>one()</script>"));
});
