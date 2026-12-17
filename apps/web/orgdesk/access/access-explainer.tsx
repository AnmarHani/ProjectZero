// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import {
  Drawer,
  DrawerBody,
  DrawerHeader,
  DrawerHeaderActions,
  DrawerPanel,
} from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { accessService } from "@/orgdesk/services/access.service";
import type { TAccessReason, TPlace } from "@/orgdesk/services/access.service";

type Props = {
  person: { id: string; name: string };
  /** With the organization, what the person has anywhere. */
  place: TPlace;
  onClose: () => void;
};

/** "Why does this person have access?": one line for each way in, in Plane's side panel. */
export function AccessExplainer({ person, place, onClose }: Props) {
  const { t, currentLocale } = useTranslation();
  const {
    data: reasons,
    error,
    mutate,
  } = useSWR(["od-explain", person.id, JSON.stringify(place)], () => accessService.explain(person.id, place));
  const title = t("od-access:why.title", { name: person.name });

  const wayIn = ({ kind, via, until }: TAccessReason) => {
    if (kind === "emergency_access") {
      const time = new Intl.DateTimeFormat(currentLocale, { dateStyle: "medium", timeStyle: "short" });
      return t("od-access:why.emergency", { time: time.format(new Date(until ?? "")) });
    }
    if (!via || via.kind === "person") return t("od-access:why.by_name");
    return t(`od-access:why.through.${via.kind}`, { name: via.label });
  };
  const history = ({ by, since }: TAccessReason) =>
    by
      ? t("od-access:why.added", { name: by.display_name, date: renderFormattedDate(since) })
      : t("od-access:why.added_on", { date: renderFormattedDate(since) });

  return (
    <Drawer open swipeDirection="right" onOpenChange={(open) => !open && onClose()}>
      <DrawerPanel variant="overlay" side="end" size="sm" aria-label={title}>
        <DrawerHeader>
          <DrawerHeaderActions side="start">
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("close")}
              onClick={onClose}
              icon={<Icon icon={CloseOutline} />}
            />
          </DrawerHeaderActions>
        </DrawerHeader>
        <DrawerBody render={<div className="vertical-scrollbar scrollbar-sm" />}>
          <div className="flex flex-col gap-4 pb-6">
            <h2 className="text-h5-medium break-words text-primary">{title}</h2>
            {!reasons && !error && (
              <Loader className="flex flex-col gap-3">
                <Loader.Item height="48px" width="100%" />
                <Loader.Item height="48px" width="100%" />
              </Loader>
            )}
            {!reasons && error && (
              <div className="flex items-center justify-between gap-2 text-body-xs-regular text-tertiary">
                {t("od-access:why.could_not_load")}
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("common.retry")}
                  onClick={() => void mutate()}
                />
              </div>
            )}
            {reasons?.length === 0 && (
              <p className="text-body-xs-regular text-tertiary">{t("od-access:why.nothing", { name: person.name })}</p>
            )}
            <ol className="flex flex-col divide-y divide-subtle">
              {reasons?.map((reason) => (
                <li
                  key={`${reason.grant}:${reason.via?.kind}:${reason.via?.id}`}
                  className="flex flex-col gap-0.5 py-3"
                >
                  <span className="text-body-sm-medium text-primary">
                    {[reason.role?.name.label, reason.label ?? t("od-access:why.hidden")].filter(Boolean).join(" · ")}
                  </span>
                  <span className="text-body-xs-regular text-secondary">{wayIn(reason)}</span>
                  <span className="text-caption-md-regular text-tertiary">{history(reason)}</span>
                </li>
              ))}
            </ol>
          </div>
        </DrawerBody>
      </DrawerPanel>
    </Drawer>
  );
}
