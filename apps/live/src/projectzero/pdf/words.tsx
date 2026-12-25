// SPDX-License-Identifier: AGPL-3.0-only

import { Text } from "@react-pdf/renderer";
import { createContext, useContext } from "react";
import type { ReactNode } from "react";
import type { TextProps } from "@react-pdf/renderer";
import type { Report } from "./model";

export const Direction = createContext<Report["direction"]>("ltr");

/** The library reads it, but its types do not know it. */
type RtlStyle = NonNullable<Exclude<TextProps["style"], readonly unknown[]>>;

const ARABIC = /\p{Script=Arabic}/u;
const LATIN = /\p{Script=Latin}/u;

/** The direction of the report, except for a text without a single letter of its script, such as an English name. */
export function directionOf(text: string, report: Report["direction"]): Report["direction"] {
  if (report === "rtl") return LATIN.test(text) && !ARABIC.test(text) ? "ltr" : "rtl";
  return ARABIC.test(text) && !LATIN.test(text) ? "rtl" : "ltr";
}

/**
 * Text in its own direction. The library takes every text for left to right unless it is told otherwise, which puts
 * the full stop and the numbers of an Arabic sentence on the wrong side, and it does not inherit this.
 */
export function Words({ style, children, ...text }: TextProps & { children?: ReactNode }) {
  const direction = directionOf([children].flat().join(""), useContext(Direction));
  const styles = Array.isArray(style) ? style : style ? [style] : [];
  return (
    <Text {...text} style={[{ direction } as RtlStyle, ...styles]}>
      {children}
    </Text>
  );
}
