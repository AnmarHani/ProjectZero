// SPDX-License-Identifier: AGPL-3.0-only

import postcss from "postcss";

// Plane writes "left" and "right" in its styles. This PostCSS plugin turns them into "start" and "end" in the built
// stylesheet, so that pages mirror in Arabic. In a left-to-right page nothing changes.

const SIDE = { left: "start", right: "end" };
const CORNER = {
  "top-left": "start-start",
  "top-right": "start-end",
  "bottom-left": "end-start",
  "bottom-right": "end-end",
};
/** `text-align: start` follows the language of each text. These follow the page; our stylesheet sets them. */
const ALIGN = {
  left: "var(--pz-start, start)",
  start: "var(--pz-start, start)",
  right: "var(--pz-end, end)",
  end: "var(--pz-end, end)",
};

const PROPERTIES = [
  [/^((?:scroll-)?(?:margin|padding))-(left|right)$/, (_, name, side) => `${name}-inline-${SIDE[side]}`],
  [/^border-(left|right)(-(?:width|color|style))?$/, (_, side, part = "") => `border-inline-${SIDE[side]}${part}`],
  [/^border-((?:top|bottom)-(?:left|right))-radius$/, (_, corner) => `border-${CORNER[corner]}-radius`],
  [/^(left|right)$/, (_, side) => `inset-inline-${SIDE[side]}`],
];
/** Four values: top, right, bottom, left. */
const FOUR_SIDES = /^(inset|margin|padding|scroll-margin|scroll-padding|border)(-width|-color|-style)?$/;

/** Half the width is the middle on both sides. Plane centres with it, together with a translate that does not mirror. */
const MIDDLE = /^(50%|calc\(1 ?\/ ?2 ?\* ?100%\))$/;

/** A distance that a script measured from the left edge, in every direction: the line under the active tab. */
const MEASURED = /var\(--active-tab-(left|right)\)/;

/** Rules for one direction, and for the side on which a popup really opened. */
const FIXED = /\[dir[\]=]|:dir\(|\[data-side=["']?(left|right)/;

function rewrite(decl, report) {
  const { prop, value } = decl;

  if (prop === "text-align") {
    if (ALIGN[value]) decl.value = ALIGN[value];
    return;
  }
  if (prop === "float" || prop === "clear") {
    if (SIDE[value]) decl.value = `inline-${SIDE[value]}`;
    return;
  }
  if ((prop === "left" || prop === "right") && (MIDDLE.test(value) || MEASURED.test(value))) return;

  for (const [pattern, name] of PROPERTIES) {
    if (pattern.test(prop)) {
      decl.prop = prop.replace(pattern, name);
      return;
    }
  }

  const four = prop.match(FOUR_SIDES);
  if (four || prop === "border-radius") {
    const parts = postcss.list.space(value);
    if (parts.length !== 4) return;
    if (!four) {
      report(decl);
      return;
    }
    const [top, right, bottom, left] = parts;
    const [, name, part = ""] = four;
    decl.cloneBefore({ prop: `${name}-block${part}`, value: `${top} ${bottom}` });
    decl.replaceWith(decl.clone({ prop: `${name}-inline${part}`, value: `${left} ${right}` }));
  }
}

export default function logicalProperties() {
  return {
    postcssPlugin: "projectzero-logical-properties",
    // After Tailwind, which writes its classes in `Once`.
    OnceExit(root, { result }) {
      const report = (decl) =>
        decl.warn(result, `"${decl}" has four corners and is not mirrored. Write the corners one by one.`);
      root.walkDecls((decl) => {
        for (let node = decl.parent; node; node = node.parent) if (FIXED.test(node.selector ?? "")) return;
        rewrite(decl, report);
      });
    },
  };
}
logicalProperties.postcss = true;
