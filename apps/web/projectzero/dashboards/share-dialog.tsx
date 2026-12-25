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
import { ProjectZeroAudiencePicker } from "@/projectzero/components/audience-picker";
import { label } from "@/projectzero/i18n/label";
import { toBody } from "@/projectzero/services/access.service";
import type { TEntry, TEntryKind } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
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
  const withdrawOnly = dashboard.can_publish === false;

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setError(undefined);
    try {
      const updated = await dashboardService.share(dashboard.id, {
        view: withdrawOnly ? [] : toBody(view),
        edit: withdrawOnly ? [] : toBody(edit),
      });
      await mutate((key) => Array.isArray(key) && key[0] === "pz-dashboard" && key[2] === updated.id, updated, {
        revalidate: false,
      });
      void mutate((key) => Array.isArray(key) && key[0] === "pz-dashboards");
      onClose();
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-common:try_again"));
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
                <DialogTitle>{t("pz-dashboards:share.title", { name })}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4 pb-2">
                {withdrawOnly ? (
                  <p className="text-body-sm-regular text-secondary">{t("pz-dashboards:share.withdraw_hint")}</p>
                ) : (
                  <>
                    <ProjectZeroAudiencePicker
                      label={t("pz-dashboards:share.who_can_view")}
                      kinds={KINDS}
                      value={view}
                      onChange={setView}
                      disabled={isSaving}
                    />
                    <ProjectZeroAudiencePicker
                      label={t("pz-dashboards:share.who_can_edit")}
                      kinds={KINDS}
                      value={edit}
                      onChange={setEdit}
                      disabled={isSaving}
                    />
                    <p className="flex items-start gap-2 rounded-md border-sm border-subtle bg-layer-1 p-3 text-body-xs-regular text-secondary">
                      <span className="mt-0.5 shrink-0">
                        <Icon icon={LockOutline} tint="tertiary" />
                      </span>
                      <span>{t("pz-dashboards:share.privacy_note")}</span>
                    </p>
                  </>
                )}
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
              label={t(withdrawOnly ? "pz-dashboards:share.withdraw" : "pz-dashboards:share.save")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** "Share" button in the dashboard header toolbar, rendered only for the dashboard's owner. */
export function ProjectZeroShareToolbar({ dashboard }: { dashboard: TDashboard }) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);

  if (!dashboard.is_mine || (!dashboard.is_shared && dashboard.can_publish === false)) return null;
  const action = t(dashboard.can_publish === false ? "pz-dashboards:share.withdraw" : "pz-dashboards:share.action");

  return (
    <>
      <div className="hidden sm:flex">
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          icon={<Icon icon={MembersOutline} />}
          label={action}
          onClick={() => setIsOpen(true)}
        />
      </div>
      <div className="flex sm:hidden">
        <IconButton
          variant="secondary"
          size="md"
          aria-label={action}
          icon={<Icon icon={MembersOutline} />}
          onClick={() => setIsOpen(true)}
        />
      </div>
      {isOpen && <ShareDashboardDialog dashboard={dashboard} onClose={() => setIsOpen(false)} />}
    </>
  );
}
