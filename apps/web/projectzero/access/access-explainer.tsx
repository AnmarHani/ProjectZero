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
import { dateAndTime } from "@/projectzero/i18n/dates";
import { accessService } from "@/projectzero/services/access.service";
import type { TAccessReason, TPlace } from "@/projectzero/services/access.service";

type Props = {
  person: { id: string; name: string };
  /** With the organization, what the person has anywhere. */
  place: TPlace;
  onClose: () => void;
};

/** "Why does this person have access?": one line for each way in, in Plane's side panel. */
export function AccessExplainer({ person, place, onClose }: Props) {
  const { t } = useTranslation();
  const title = t("pz-access:why.title", { name: person.name });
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
          <AccessReasons person={person} place={place} />
        </DrawerBody>
      </DrawerPanel>
    </Drawer>
  );
}

/** The same in a page, such as the tab Access of a person. */
export function AccessReasons({ person, place }: Omit<Props, "onClose">) {
  const { t } = useTranslation();
  const {
    data: reasons,
    error,
    mutate,
  } = useSWR(["pz-explain", person.id, JSON.stringify(place)], () => accessService.explain(person.id, place));

  const wayIn = ({ kind, via, until }: TAccessReason) => {
    if (kind === "emergency_access") {
      return t("pz-access:why.emergency", { time: until ? dateAndTime(until) : "" });
    }
    if (!via || via.kind === "person") return t("pz-access:why.by_name");
    return t(`pz-access:why.through.${via.kind}`, { name: via.label });
  };
  const history = ({ by, since }: TAccessReason) =>
    by
      ? t("pz-access:why.added", { name: by.display_name, date: renderFormattedDate(since) })
      : t("pz-access:why.added_on", { date: renderFormattedDate(since) });

  return (
    <div className="flex flex-col gap-4 pb-6">
      <h2 className="text-h5-medium break-words text-primary">{t("pz-access:why.title", { name: person.name })}</h2>
      {!reasons && !error && (
        <Loader className="flex flex-col gap-3">
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="48px" width="100%" />
        </Loader>
      )}
      {!reasons && error && (
        <div className="flex items-center justify-between gap-2 text-body-xs-regular text-tertiary">
          {t("pz-access:why.could_not_load")}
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
        <p className="text-body-xs-regular text-tertiary">{t("pz-access:why.nothing", { name: person.name })}</p>
      )}
      <ol className="flex flex-col divide-y divide-subtle">
        {reasons?.map((reason) => (
          <li key={`${reason.grant}:${reason.via?.kind}:${reason.via?.id}`} className="flex flex-col gap-0.5 py-3">
            <span className="text-body-sm-medium text-primary">
              {[reason.role?.name.label, reason.label ?? t("pz-access:why.hidden")].filter(Boolean).join(" · ")}
            </span>
            <span className="text-body-xs-regular text-secondary">{wayIn(reason)}</span>
            <span className="text-caption-md-regular text-tertiary">{history(reason)}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
