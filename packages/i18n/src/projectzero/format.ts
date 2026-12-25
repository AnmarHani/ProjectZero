// SPDX-License-Identifier: AGPL-3.0-only

import ICU from "i18next-icu";
import type { IcuInstance } from "i18next-icu";

type TRewrite = (text: string) => string;
type TLookup = { resolved?: { res?: string } };

// The types of the package leave `parse` out.
interface IFormatter extends IcuInstance {
  parse(text: string, values: object, language: string, namespace: string, key: string, info?: TLookup): string;
}
const Formatter = ICU as unknown as new () => IFormatter;

let rewrite: TRewrite = (text) => text;
let formatter: IFormatter | undefined;
const remember = (one: IFormatter): void => {
  formatter = one;
};

/** Change every text of the catalogues before its values are filled in, so that what people typed is never changed. */
export function registerTextRewrite(change: TRewrite): void {
  rewrite = change;
  formatter?.clearCache();
}

/** Digits are Western and dates Gregorian in both languages. */
export const formatOptions = {
  parseLngForICU: (language: string) => (language === "ar" ? "ar-u-nu-latn-ca-gregory" : language),
};

export class ProjectZeroFormat extends Formatter {
  override init(...options: Parameters<IFormatter["init"]>): void {
    super.init(...options);
    remember(this);
  }

  override parse(
    text: string,
    values: object,
    language: string,
    namespace: string,
    key: string,
    info?: TLookup
  ): string {
    // A text that was not found is the key itself, and Plane also passes things that people typed as a key.
    return super.parse(info?.resolved?.res ? rewrite(text) : text, values, language, namespace, key, info);
  }
}

/** A text of the code with its values, which are {1}, {2} and so on. */
export function filled(text: string, values: (string | number)[], language: string): string {
  const said = rewrite(text);
  if (!/\{\d, plural,/.test(said))
    return said.replace(/\{(\d)\}/g, (all, n: string) => String(values[Number(n) - 1] ?? all));
  const named = Object.fromEntries(
    values.map((value, i) => [i + 1, /^\d+$/.test(String(value)) ? Number(value) : value])
  );
  return formatter?.parse(said, named, language, "literal", text) ?? said;
}
