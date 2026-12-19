// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSWRConfig } from "swr";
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
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { LockOutline, MembersOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { OrgdeskAudiencePicker } from "@/orgdesk/components/audience-picker";
import { label } from "@/orgdesk/i18n/label";
import { toBody } from "@/orgdesk/services/access.service";
import type { TEntry, TEntryKind } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { dashboardService } from "./dashboard.service";
import type { TDashboard } from "./types";

const KINDS: TEntryKind[] = ["person", "team", "department", "everyone"];

type Props = { dashboard: TDashboard; onClose: () => void };

/** Who can view and who can edit a dashboard, for its owner alone. */
export function ShareDashboardDialog({ dashboard, onClose }: Props) {
  const { t, currentLocale } = useTranslation();
  const { mutate } = useSWRConfig();
  const [view, setView] = useState<TEntry[]>(() => dashboard.sharing.view);
  const [edit, setEdit] = useState<TEntry[]>(() => dashboard.sharing.edit);
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);

  const name = label(dashboard.name, currentLocale);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setError(undefined);
    try {
      const updated = await dashboardService.share(dashboard.id, {
        view: toBody(view),
        edit: toBody(edit),
      });
      await mutate((key) => Array.isArray(key) && key[0] === "od-dashboard" && key[2] === updated.id, updated, {
        revalidate: false,
      });
      void mutate((key) => Array.isArray(key) && key[0] === "od-dashboards");
      onClose();
    } catch (refusal) {
      setError((refusal as TOdError).message || t("od-common:try_again"));
      setIsSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !isSaving && onClose()}>
      <DialogContent size="md">
        <form onSubmit={(event) => void save(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("od-dashboards:share.title", { name })}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4 pb-2">
                <OrgdeskAudiencePicker
                  label={t("od-dashboards:share.who_can_view")}
                  kinds={KINDS}
                  value={view}
                  onChange={setView}
                  disabled={isSaving}
                />
                <OrgdeskAudiencePicker
                  label={t("od-dashboards:share.who_can_edit")}
                  kinds={KINDS}
                  value={edit}
                  onChange={setEdit}
                  disabled={isSaving}
                />
                <p className="flex items-start gap-2 rounded-md border-sm border-subtle bg-layer-1 p-3 text-body-xs-regular text-secondary">
                  <span className="mt-0.5 shrink-0">
                    <Icon icon={LockOutline} tint="tertiary" />
                  </span>
                  <span>{t("od-dashboards:share.privacy_note")}</span>
                </p>
                {error && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {error}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              disabled={isSaving}
              onClick={onClose}
              label={t("common.cancel")}
            />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={isSaving}
              label={t("od-dashboards:share.save")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** "Share" button in the dashboard header toolbar, rendered only for the dashboard's owner. */
export function OrgdeskShareToolbar({ dashboard }: { dashboard: TDashboard }) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);

  if (!dashboard.is_mine) return null;

  return (
    <>
      <div className="hidden sm:flex">
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          icon={<Icon icon={MembersOutline} />}
          label={t("od-dashboards:share.action")}
          onClick={() => setIsOpen(true)}
        />
      </div>
      <div className="flex sm:hidden">
        <IconButton
          variant="secondary"
          size="md"
          aria-label={t("od-dashboards:share.action")}
          icon={<Icon icon={MembersOutline} />}
          onClick={() => setIsOpen(true)}
        />
      </div>
      {isOpen && <ShareDashboardDialog dashboard={dashboard} onClose={() => setIsOpen(false)} />}
    </>
  );
}
