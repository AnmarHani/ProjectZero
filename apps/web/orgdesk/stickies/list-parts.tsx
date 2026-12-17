// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { PinFilled, PinOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useSticky } from "@/hooks/use-stickies";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { MOST_PINNED } from "./floating.store";

/** The pin on a card. A pinned sticky floats from where its card was. */
export const StickyPinButton = observer(function StickyPinButton({ id }: { id: string }) {
  const { stickies: floating } = useOrgdesk();
  const { stickies } = useSticky();
  const { t } = useTranslation();
  const isPinned = !!stickies[id]?.pin;

  const toggle = (card: Element | null) => {
    if (isPinned) void floating.unpin(id);
    else if (floating.all().length >= MOST_PINNED)
      setToast({
        type: "warning",
        title: t("od-stickies:at_most.title"),
        message: t("od-stickies:at_most.text", { count: MOST_PINNED }),
      });
    else floating.pin(id, card?.getBoundingClientRect());
  };

  return (
    <IconButton
      variant="ghost"
      size="sm"
      aria-label={t(isPinned ? "od-stickies:unpin" : "od-stickies:pin")}
      icon={<Icon icon={isPinned ? PinFilled : PinOutline} />}
      onClick={(event) => toggle(event.currentTarget.closest("[data-sticky]"))}
    />
  );
});

/** On a pinned card, which only a search and a narrow screen show. */
export const PinnedMark = observer(function PinnedMark({ id }: { id: string }) {
  const { stickies } = useSticky();
  const { t } = useTranslation();
  if (!stickies[id]?.pin) return null;
  return (
    <p className="flex items-center gap-1 px-4 pt-3 text-caption-md-medium text-secondary">
      <PinFilled aria-hidden className="size-3.5 shrink-0" />
      {t("od-stickies:pinned")}
    </p>
  );
});

/** In the header of the Stickies page, so that the list does not move: how many stickies float, and are not in it. */
export const FloatingStickiesLine = observer(function FloatingStickiesLine({ slug }: { slug: string }) {
  const { stickies: floating } = useOrgdesk();
  const { searchQuery } = useSticky();
  const { t } = useTranslation();
  const count = floating.all().length;
  if (searchQuery || !floating.hasRoom || !(count || floating.hasFailed)) return null;
  const button = { variant: "ghost", size: "sm", stretch: "auto" } as const;
  return (
    <div className="flex min-w-0 items-center gap-1 ps-2 text-body-xs-regular text-secondary">
      {floating.hasFailed ? (
        <>
          <p role="status" className="truncate">
            {t("od-stickies:not_loaded")}
          </p>
          <Button {...button} label={t("od-stickies:retry")} onClick={() => void floating.load(slug)} />
        </>
      ) : (
        <>
          <p className="truncate">{t(floating.isHidden ? "od-stickies:hidden" : "od-stickies:floating", { count })}</p>
          {floating.isHidden && (
            <Button {...button} label={t("od-stickies:show_again")} onClick={() => floating.setHidden(false)} />
          )}
          <Button {...button} label={t("od-stickies:unpin_all")} onClick={floating.unpinAll} />
        </>
      )}
    </div>
  );
});
