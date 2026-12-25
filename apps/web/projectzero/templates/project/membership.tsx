// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Menu, MenuCheckboxItem, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import type { TPayload } from "../../services/template.service";
import type { TItem } from "../draft";

type Props = { doc: TPayload; item: TItem; readOnly: boolean; set: (part: Partial<TItem>) => void };
const chip =
  "max-w-44 truncate rounded-sm bg-layer-2 px-2 py-1 text-body-xs-medium text-secondary enabled:hover:bg-layer-3";

export function Membership({ doc, item, readOnly, set }: Props) {
  const { t } = useTranslation();
  const { cycles = [], modules = [] } = doc;
  const cycle = cycles.find((row) => item.cycle === row.n);
  const selected = item.modules ?? [];
  const label = (row: { n: number; name: string }) =>
    row.name || t("pz-templates:project_editor.unnamed", { n: row.n });
  const cycleTitle = cycle ? label(cycle) : t("pz-templates:kind.cycle");
  const moduleTitle =
    modules
      .filter((row) => selected.includes(row.n))
      .map(label)
      .join(" · ") || t("pz-templates:project_editor.tabs.modules");
  return (
    <>
      {!!cycles.length && (
        <Menu>
          <MenuTrigger
            disabled={readOnly}
            render={
              <button
                type="button"
                className={chip}
                aria-label={t("pz-templates:project_editor.choose_cycle", { name: cycleTitle })}
              >
                <bdi>{cycleTitle}</bdi>
              </button>
            }
          />
          <MenuContent>
            <MenuItem label={t("pz-templates:project_editor.no_cycle")} onClick={() => set({ cycle: undefined })} />
            {cycles.map((row) => (
              <MenuItem key={row.n} label={label(row)} onClick={() => set({ cycle: row.n })} />
            ))}
          </MenuContent>
        </Menu>
      )}
      {!!modules.length && (
        <Menu>
          <MenuTrigger
            disabled={readOnly}
            render={
              <button
                type="button"
                className={chip}
                aria-label={t("pz-templates:project_editor.choose_modules", { name: moduleTitle })}
              >
                <bdi>{moduleTitle}</bdi>
              </button>
            }
          />
          <MenuContent>
            {modules.map((row) => (
              <MenuCheckboxItem
                key={row.n}
                label={label(row)}
                checked={selected.includes(row.n)}
                onCheckedChange={(checked) =>
                  set({ modules: checked ? [...selected, row.n] : selected.filter((n) => n !== row.n) })
                }
              />
            ))}
          </MenuContent>
        </Menu>
      )}
    </>
  );
}
