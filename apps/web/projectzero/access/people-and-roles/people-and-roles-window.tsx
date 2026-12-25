// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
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
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import useSize from "@/hooks/use-window-size";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { placeCacheKey } from "./helpers";
import type { TPlaceTarget } from "./helpers";
import { PeopleAndRolesPanel } from "./people-and-roles-panel";

type Props = {
  target: TPlaceTarget;
  onOpenPlace?: (target: TPlaceTarget) => void;
  onClose: () => void;
};

/** Modal window "People and roles" for any place. Becomes a full-height sheet below 640 px. */
export function PeopleAndRolesWindow({ target, onOpenPlace, onClose }: Props) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const [width] = useSize();
  const isPhone = width > 0 && width < 640;
  const placeName = target.label || t(`pz-roles:kind.${target.kind}`);
  const title = t("pz-people-and-roles:title", { place: placeName });

  const openSteps = target.approvalStepsHref
    ? () => {
        const href = target.approvalStepsHref as string;
        onClose();
        router.push(href);
      }
    : undefined;

  const content = (
    <PeopleAndRolesPanel
      key={placeCacheKey(target)}
      target={target}
      compact={isPhone}
      onOpenPlace={onOpenPlace}
      onOpenApprovalSteps={openSteps}
    />
  );

  if (isPhone) {
    return (
      <Drawer open modal swipeDirection="right" onOpenChange={(open) => !open && onClose()}>
        <DrawerPanel variant="overlay" side="end" size="md" backdrop aria-label={title}>
          <DrawerHeader>
            <h2 className="min-w-0 flex-1 text-h6-medium break-words text-primary">{title}</h2>
            <DrawerHeaderActions side="end">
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
              {content}
              <div className="flex justify-end border-t border-subtle pt-3">
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  label={t("pz-people-and-roles:done")}
                  onClick={onClose}
                />
              </div>
            </div>
          </DrawerBody>
        </DrawerPanel>
      </Drawer>
    );
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="lg">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{title}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody tabIndex={0} render={<div className="vertical-scrollbar scrollbar-sm" />}>
            <div className="pb-2">{content}</div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-people-and-roles:done")}
            onClick={onClose}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}

/** Mounted once in GlobalModals so opening from any sidebar three-dots menu survives menu close. */
export const ProjectZeroPeopleAndRolesRoot = observer(function ProjectZeroPeopleAndRolesRoot() {
  const { peopleAndRoles } = useProjectZero();
  const { target } = peopleAndRoles;
  if (!target) return null;
  return (
    <PeopleAndRolesWindow
      key={placeCacheKey(target)}
      target={target}
      onOpenPlace={peopleAndRoles.open}
      onClose={peopleAndRoles.close}
    />
  );
});
