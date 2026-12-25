// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { GROUPS } from "../edit";
import { Shape } from "../shapes";
import type { TItemType } from "../types";

type TGrid = { current?: TItemType; onPick: (type: TItemType) => void };

/** Every type of question, with its shape. */
export function TypeGrid({ current, onPick }: TGrid) {
  const { t } = useTranslation();
  return (
    <div className="grid gap-4 @md:grid-cols-2 @3xl:grid-cols-4">
      {GROUPS.map(({ key, types }) => (
        <div key={key} role="group" aria-label={t(`pz-questionnaires:types.${key}`)} className="flex flex-col gap-0.5">
          <span aria-hidden className="px-2 pb-1 text-body-xs-semibold text-tertiary">
            {t(`pz-questionnaires:types.${key}`)}
          </span>
          {types.map((type) => (
            <button
              key={type}
              type="button"
              aria-pressed={current && current === type}
              className={cn(
                "flex min-h-9 cursor-pointer items-center gap-2.5 rounded-md px-2 text-start text-body-sm-regular text-primary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong pointer-coarse:min-h-11",
                current === type && "bg-accent-subtle font-medium"
              )}
              onClick={() => onPick(type)}
            >
              <Shape type={type} className="size-4.5 text-accent-primary" />
              {t(`pz-questionnaires:type.${type}`)}
            </button>
          ))}
        </div>
      ))}
    </div>
  );
}

type TPicker = TGrid & { trigger: React.ReactElement };

export function TypePicker({ trigger, onPick, current }: TPicker) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <Popover open={isOpen} onOpenChange={setIsOpen}>
      <PopoverTrigger render={trigger} />
      <PopoverContent side="bottom" align="start">
        <PopoverBody>
          <div className="@container w-[min(28rem,calc(100vw-3rem))]">
            <TypeGrid
              current={current}
              onPick={(type) => {
                setIsOpen(false);
                onPick(type);
              }}
            />
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}
