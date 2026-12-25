// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { allAreas, hasAll, withLevel } from "./model";
import type { TArea, TAreas, TLevel } from "./types";

type Props = {
  offered: TArea[];
  value: TAreas;
  onChange: (areas: TAreas) => void;
  /** Instead of the usual words, which are about a token. */
  label?: string;
  about?: string;
  error?: string;
};

const LEVELS: TLevel[] = ["read", "write"];

/** Stays in sight, because the boxes below say nothing without it. */
const HEAD = "sticky -top-0.5 z-1 bg-layer-1 py-2 font-medium";

/** Every area with a box for reading and one for changing. Who may change something may read it too. */
export function AreasField({ offered, value, onChange, label, about, error }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const chosen = Object.keys(value).length;

  const set = (area: string, level: TLevel, isOn: boolean) => {
    if (level === "write") return onChange(withLevel(value, area, isOn ? "write" : "read"));
    return onChange(withLevel(value, area, isOn ? "read" : undefined));
  };
  const setAll = (level: TLevel, isOn: boolean) => {
    if (level === "write") return onChange(allAreas(offered, isOn ? "write" : "read"));
    return onChange(isOn ? { ...allAreas(offered, "read"), ...value } : {});
  };

  return (
    <div role="group" aria-labelledby={`${id}label`} aria-describedby={`${id}about`} className="flex flex-col gap-2">
      <div className="flex flex-col gap-0.5">
        <span id={`${id}label`} className="text-body-xs-medium text-primary">
          {label ?? t("pz-tokens:form.areas")}
        </span>
        <span id={`${id}about`} className="text-caption-md-regular text-tertiary">
          {about ?? t("pz-tokens:form.areas_about")}
        </span>
      </div>
      {error && (
        <p role="alert" className="text-caption-md-regular text-danger-primary">
          {error}
        </p>
      )}
      <table className="w-full border-separate border-spacing-0 rounded-lg border border-subtle">
        <thead className="text-caption-md-medium text-secondary">
          <tr>
            <th scope="col" className={cn(HEAD, "rounded-ss-lg px-3 text-start")}>
              {t("pz-tokens:form.area")}
            </th>
            {LEVELS.map((level) => (
              <th key={level} scope="col" className={cn(HEAD, "w-18 px-1 last:rounded-se-lg")}>
                <span className="flex flex-col items-center gap-1.5">
                  {t(`pz-tokens:level.${level}`)}
                  <Checkbox
                    aria-label={t(`pz-tokens:form.all.${level}`)}
                    checked={hasAll(value, offered, level)}
                    indeterminate={
                      !hasAll(value, offered, level) &&
                      (level === "read" ? chosen > 0 : Object.values(value).includes("write"))
                    }
                    onCheckedChange={(isOn) => setAll(level, isOn)}
                  />
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {offered.map(({ area, name, about: holds, levels }) => (
            <tr key={area}>
              <th scope="row" className="font-normal border-t border-subtle px-3 py-2.5 text-start">
                <span className="block text-body-xs-medium text-primary">{name}</span>
                <span className="block text-caption-md-regular text-tertiary">{holds}</span>
              </th>
              {LEVELS.map((level) => (
                <td key={level} className="border-t border-subtle px-1 py-2.5">
                  {levels.includes(level) && (
                    <span className="flex justify-center">
                      <Checkbox
                        aria-label={t(`pz-tokens:form.one.${level}`, { area: name })}
                        checked={value[area] === level || value[area] === "write"}
                        onCheckedChange={(isOn) => set(area, level, isOn)}
                      />
                    </span>
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
