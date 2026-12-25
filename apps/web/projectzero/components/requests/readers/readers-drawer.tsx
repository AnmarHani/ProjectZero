// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import {
  Drawer,
  DrawerBody,
  DrawerHeader,
  DrawerHeaderActions,
  DrawerPanel,
} from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline, GroupOutline, LockOutline, UserCogOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { listOf } from "@/projectzero/components/personal-tasks/schedule";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { isolated } from "@/projectzero/i18n/label";
import type { TRequestReaders } from "../types";
import { linesOf } from "./readers";
import type { TReason } from "./readers";

type Props = {
  readers: TRequestReaders;
  /** Whether it is about a request that was sent, or about what sending one will do. */
  isSent: boolean;
  onClose: () => void;
};

/** Everybody who can read a request, each with the reasons in a sentence, in Plane's side panel. */
export const ReadersDrawer = observer(function ReadersDrawer({ readers, isSent, onClose }: Props) {
  const { t, currentLocale } = useTranslation();
  const { getUserDetails } = useMember();
  const title = t(`pz-request-readers:${isSent ? "title" : "title_before"}`);

  const because = ({ kind, steps = [], as, until }: TReason) => {
    if (kind === "emergency") return t("pz-request-readers:emergency", { time: isolated(dateAndTime(until ?? "")) });
    if (kind !== "approvers") return t(`pz-request-readers:${kind}`);
    const numbers = { n: steps.length, steps: listOf(steps.map(String), currentLocale) };
    const asked = as && ["alternative", "managers", "fallback", "stand_in"].includes(as) ? as : "approver";
    return t(`pz-request-readers:approver.${asked}`, numbers);
  };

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
            <h2 className="text-h5-medium text-primary">{title}</h2>
            <ul className="flex flex-col divide-y divide-subtle">
              {linesOf(readers).map(({ key, id, name, count, reasons }) => (
                <li key={key} className="flex items-start gap-2.5 py-3">
                  {id ? (
                    <Avatar
                      size="sm"
                      src={getFileURL(getUserDetails(id)?.avatar_url ?? "")}
                      alt={name}
                      fallback={name[0]}
                      aria-hidden="true"
                    />
                  ) : (
                    <span className="grid size-6 shrink-0 place-items-center text-tertiary" aria-hidden="true">
                      {count === null ? <UserCogOutline className="size-4" /> : <GroupOutline className="size-4" />}
                    </span>
                  )}
                  <div className="flex min-w-0 flex-col gap-0.5">
                    <span className="text-body-sm-medium break-words text-primary">
                      {count === null ? (
                        <bdi>{name}</bdi>
                      ) : (
                        t("pz-new-request:readers.several", { name: isolated(name), n: count })
                      )}
                    </span>
                    {reasons.map((reason) => (
                      <span key={reason.kind} className="text-body-xs-regular text-secondary">
                        {because(reason)}
                      </span>
                    ))}
                  </div>
                </li>
              ))}
              <li className="flex items-start gap-2.5 py-3">
                <span className="grid size-6 shrink-0 place-items-center text-tertiary" aria-hidden="true">
                  {readers.admins_can_read ? <GroupOutline className="size-4" /> : <LockOutline className="size-4" />}
                </span>
                <div className="flex min-w-0 flex-col gap-0.5">
                  <span className="text-body-sm-medium text-primary">{t("pz-request-readers:admins.name")}</span>
                  <span className="text-body-xs-regular text-secondary">
                    {t(`pz-request-readers:admins.${readers.admins_can_read ? "can" : "cannot"}`)}
                  </span>
                </div>
              </li>
            </ul>
          </div>
        </DrawerBody>
      </DrawerPanel>
    </Drawer>
  );
});
