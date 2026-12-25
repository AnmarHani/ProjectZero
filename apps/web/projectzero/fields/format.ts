// SPDX-License-Identifier: AGPL-3.0-only

import { label } from "@/projectzero/i18n/label";
import ar from "@/projectzero/i18n/ar/fields.json";
import en from "@/projectzero/i18n/en/fields.json";
import { filesOf, idsOf, storedType } from "./types";
import type { TField, TFieldValue } from "./types";

const NO_DECIMALS = new Set("BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX VND VUV XAF XOF XPF".split(" "));
const THREE_DECIMALS = new Set("BHD IQD JOD KWD LYD OMR TND".split(" "));

/** How many decimals an amount in this currency can have, as the server counts them. */
export const decimalsOf = (currency = ""): number => {
  if (NO_DECIMALS.has(currency)) return 0;
  return THREE_DECIMALS.has(currency) ? 3 : 2;
};

/** The server never sends an empty text, but a form can hold one. */
export const isEmptyValue = (value: TFieldValue | undefined): value is null | undefined =>
  value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0);

// `Intl` reads a number that is text digit by digit, so a long one is not rounded on the way. The types do not know it.
const exact = (value: TFieldValue) => String(value) as unknown as number;

/** In every language with the digits 0 to 9 and the years that we count. */
const digits = { numberingSystem: "latn" } as const;
const dates = (locale: string): Intl.DateTimeFormatOptions => ({
  ...digits,
  calendar: "gregory",
  year: "numeric",
  month: "short",
  day: locale === "ar" ? "numeric" : "2-digit",
});

/**
 * A value as text, for chips, tables, exports and screen readers. Nothing for an empty one. Only the caller knows the
 * people, so a person has no text without `nameOf`.
 */
export function displayValue(
  { type, config, options }: Pick<TField, "type" | "config" | "options">,
  value: TFieldValue | undefined,
  locale: string,
  timeZone: string,
  nameOf?: (userId: string) => string | undefined
): string {
  const texts = locale === "ar" ? ar : en;
  if (isEmptyValue(value)) return "";
  if (typeof value === "object") {
    if ("error" in value) return "–";
    if ("private" in value) return texts.private;
    if ("ref" in value) return `${value.ref} ${value.name}`;
    if ("name" in value) return value.name;
  }
  const comma = locale === "ar" ? "، " : ", ";
  switch (storedType({ type, config })) {
    case "number":
      return new Intl.NumberFormat(locale, { ...digits, maximumFractionDigits: 6 }).format(exact(value));
    case "money": {
      const currency = type === "formula" ? (config.result_type?.split(":")[1] ?? config.currency) : config.currency;
      const fraction = decimalsOf(currency);
      return new Intl.NumberFormat(locale, {
        ...digits,
        ...(currency && { style: "currency", currency }),
        // "US$" turns into "$US" between Arabic words, and the code is what the field shows when it is edited.
        ...(locale === "ar" && { currencyDisplay: "code" }),
        minimumFractionDigits: fraction,
        maximumFractionDigits: fraction,
      }).format(exact(value));
    }
    case "progress":
      return new Intl.NumberFormat(locale, { ...digits, style: "percent" }).format(Number(value) / 100);
    case "rating":
      return texts.rating.replace("{value}", String(value));
    case "checkbox":
      return value ? texts.yes : texts.no;
    case "date":
      return new Intl.DateTimeFormat(locale, { ...dates(locale), timeZone: "UTC" }).format(new Date(String(value)));
    case "datetime":
      return new Intl.DateTimeFormat(locale, {
        ...dates(locale),
        hour: "numeric",
        minute: "2-digit",
        timeZone,
      }).format(new Date(String(value)));
    case "dropdown":
    case "labels":
      return optionsOf(options, value)
        .map((option) => label(option.label, locale))
        .join(comma);
    case "person":
      return nameOf?.(String(value)) ?? "";
    case "people":
      return idsOf(value)
        .flatMap((id) => nameOf?.(id) || [])
        .join(comma);
    case "files":
      return filesOf(value)
        .map(({ name }) => name)
        .join(comma);
    default:
      return String(value);
  }
}

/** The chosen options, in the order in which the field has them. */
export const optionsOf = <T extends { id: string }>(options: T[], value: TFieldValue | undefined): T[] =>
  options.filter(({ id }) => (Array.isArray(value) ? idsOf(value).includes(id) : value === id));

/** Those that can be chosen now: no archived one, except where it is the value already. */
export const offeredOptions = <T extends { id: string; archived?: boolean }>(
  options: T[],
  value: TFieldValue | undefined
): T[] => {
  const chosen = new Set(optionsOf(options, value));
  return options.filter((option) => !option.archived || chosen.has(option));
};
