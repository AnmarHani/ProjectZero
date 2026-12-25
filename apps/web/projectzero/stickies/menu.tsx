// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  Menu,
  MenuContent,
  MenuItem,
  MenuSeparator,
  MenuSubmenu,
  MenuSubmenuContent,
  MenuSubmenuTrigger,
  MenuTrigger,
} from "@makeplane/propel/components/menu";
import {
  ArrowExpandOutline,
  ChevronDownOutline,
  DeleteOutline,
  HideOutline,
  MinusOutline,
  MoreHorizontalOutline,
  MovePageOutline,
  PaletteOutline,
  UnpinOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { STICKY_COLORS_LIST } from "@/components/editor/sticky-editor/color-palette";
import { StickyDeleteModal } from "@/components/stickies/delete-modal";
import { useStickyOperations } from "@/components/stickies/sticky/use-operations";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TFloating } from "./floating.store";
import { boxOf, inside, shareOf, sizeOf, uncovered } from "./place";
import { useHideStickies } from "./use-hide-stickies";

const CORNERS = [
  ["top_left", 0, 0],
  ["top_right", 1, 0],
  ["bottom_left", 0, 1],
  ["bottom_right", 1, 1],
] as const;

const SIZES = [
  ["small", 220, 160],
  ["medium", 280, 240],
  ["large", 440, 420],
] as const;

type TProps = { sticky: TFloating; slug: string; onFold: () => void; onLeave: () => void };

export const FloatingStickyMenu = observer(function FloatingStickyMenu({ sticky, slug, onFold, onLeave }: TProps) {
  const { stickies: floating } = useProjectZero();
  const { t } = useTranslation();
  const { stickyOperations } = useStickyOperations({ workspaceSlug: slug });
  const hideAll = useHideStickies();
  const [isDeleting, setIsDeleting] = useState(false);
  const { id, pin } = sticky;

  const moveTo = (x: number, y: number) => {
    const { area } = floating;
    const others = floating.all().filter((other) => other.id !== id);
    const place = uncovered(
      boxOf({ ...pin, x, y }, area),
      others.map((other) => boxOf(other.pin, area)),
      area
    );
    void floating.change(id, shareOf(place, area));
  };
  const resizeTo = (width: number, height: number) => {
    const { area } = floating;
    const size = sizeOf({ ...pin, width, height }, area);
    void floating.change(id, { width, height, ...shareOf(inside({ ...boxOf(pin, area), ...size }, area), area) });
  };

  return (
    <>
      <StickyDeleteModal
        isOpen={isDeleting}
        handleClose={() => setIsDeleting(false)}
        handleSubmit={async () => {
          onLeave();
          await stickyOperations.remove(id);
        }}
      />
      <Menu>
        <MenuTrigger
          render={
            <IconButton
              variant="ghost"
              size="xs"
              icon={<Icon icon={MoreHorizontalOutline} />}
              aria-label={t("pz-stickies:more")}
            />
          }
        />
        <MenuContent side="bottom" align="end">
          <MenuItem
            icon={<Icon icon={UnpinOutline} />}
            label={t("pz-stickies:unpin")}
            onClick={() => {
              void floating.unpin(id);
              onLeave();
            }}
          />
          <MenuItem
            icon={<Icon icon={pin.folded ? ChevronDownOutline : MinusOutline} />}
            label={t(pin.folded ? "pz-stickies:unfold" : "pz-stickies:fold")}
            onClick={onFold}
          />
          <MenuSubmenu>
            <MenuSubmenuTrigger icon={<Icon icon={PaletteOutline} />} label={t("pz-stickies:color")} />
            <MenuSubmenuContent sizing="auto">
              {STICKY_COLORS_LIST.map(({ key, backgroundColor }) => (
                <MenuItem
                  key={key}
                  icon={<span className="size-4 rounded-sm border border-subtle" style={{ backgroundColor }} />}
                  label={t(`pz-stickies:colors.${key}`)}
                  selected={sticky.background_color === key}
                  onClick={() => void stickyOperations.update(id, { background_color: key })}
                />
              ))}
            </MenuSubmenuContent>
          </MenuSubmenu>
          <MenuSubmenu>
            <MenuSubmenuTrigger icon={<Icon icon={MovePageOutline} />} label={t("pz-stickies:move_to")} />
            <MenuSubmenuContent sizing="auto">
              {CORNERS.map(([corner, x, y]) => (
                <MenuItem key={corner} label={t(`pz-stickies:corners.${corner}`)} onClick={() => moveTo(x, y)} />
              ))}
            </MenuSubmenuContent>
          </MenuSubmenu>
          <MenuSubmenu>
            <MenuSubmenuTrigger icon={<Icon icon={ArrowExpandOutline} />} label={t("pz-stickies:size")} />
            <MenuSubmenuContent sizing="auto">
              {SIZES.map(([size, width, height]) => (
                <MenuItem key={size} label={t(`pz-stickies:sizes.${size}`)} onClick={() => resizeTo(width, height)} />
              ))}
            </MenuSubmenuContent>
          </MenuSubmenu>
          <MenuSeparator />
          <MenuItem
            icon={<Icon icon={HideOutline} />}
            label={t("pz-stickies:hide")}
            onClick={() => {
              hideAll();
              onLeave();
            }}
          />
          <MenuItem
            variant="danger"
            icon={<Icon icon={DeleteOutline} />}
            label={t("pz-stickies:delete")}
            onClick={() => setIsDeleting(true)}
          />
        </MenuContent>
      </Menu>
    </>
  );
});
