// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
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
import { InputField } from "@makeplane/propel/components/input-field";
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from "@makeplane/propel/components/menu";
import { AddOutline, DeleteOutline, ViewsOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { projectsOverviewService } from "@/projectzero/services/projects-overview.service";
import type { TOverviewView } from "@/projectzero/services/projects-overview.service";

const NAME_LENGTH = 80;

type Props = {
  views: TOverviewView[];
  /** What the page shows now. */
  query: string;
  onOpen: (query: string) => void;
  onChanged: (views: TOverviewView[]) => void;
};

/** The person's own views of the overview: a name for what they filter and sort by. */
export function ViewsMenu({ views, query, onOpen, onChanged }: Props) {
  const { t } = useTranslation();
  const [isNaming, setIsNaming] = useState(false);
  const current = views.find((view) => view.query === query);

  const remove = async (view: TOverviewView) => {
    try {
      await projectsOverviewService.forgetView(view.id);
      onChanged(views.filter(({ id }) => id !== view.id));
      setToast({ type: "success", title: t("pz-projects-overview:views.deleted", { name: isolated(view.name) }) });
    } catch (refusal) {
      setToast({ type: "error", title: (refusal as TPzError).message || t("pz-common:try_again") });
    }
  };

  return (
    <>
      <Menu>
        <MenuTrigger
          render={
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<Icon icon={ViewsOutline} />}
              label={current?.name ?? t("pz-projects-overview:views.title")}
            />
          }
        />
        <MenuContent side="bottom" align="end">
          {views.map((view) => (
            <MenuItem key={view.id} label={view.name} selected={view === current} onClick={() => onOpen(view.query)} />
          ))}
          {views.length > 0 && <MenuSeparator />}
          {current ? (
            <MenuItem
              icon={<Icon icon={DeleteOutline} />}
              label={t("pz-projects-overview:views.delete", { name: isolated(current.name) })}
              onClick={() => void remove(current)}
            />
          ) : (
            <MenuItem
              icon={<Icon icon={AddOutline} />}
              label={t("pz-projects-overview:views.save")}
              description={query ? undefined : t("pz-projects-overview:views.nothing_chosen")}
              disabled={!query}
              onClick={() => setIsNaming(true)}
            />
          )}
        </MenuContent>
      </Menu>
      {isNaming && (
        <NameDialog
          query={query}
          onClose={() => setIsNaming(false)}
          onSaved={(view) => {
            setIsNaming(false);
            onChanged([...views, view]);
          }}
        />
      )}
    </>
  );
}

type NameProps = { query: string; onClose: () => void; onSaved: (view: TOverviewView) => void };

function NameDialog({ query, onClose, onSaved }: NameProps) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [failure, setFailure] = useState("");

  const save = async () => {
    if (!name.trim()) return setFailure(t("pz-projects-overview:views.name_needed"));
    setIsBusy(true);
    try {
      onSaved(await projectsOverviewService.keepView(name.trim(), query));
    } catch (refusal) {
      setFailure((refusal as TPzError).message || t("pz-common:try_again"));
      setIsBusy(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !isBusy && onClose()}>
      <DialogContent size="xs">
        <form
          className="contents"
          onSubmit={(event) => {
            event.preventDefault();
            if (!isBusy) void save();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-projects-overview:views.save")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="pb-2">
                <InputField
                  size="lg"
                  orientation="vertical"
                  dir="auto"
                  maxLength={NAME_LENGTH}
                  label={t("pz-projects-overview:views.name")}
                  hint={t("pz-projects-overview:views.only_you")}
                  value={name}
                  onChange={(event) => {
                    setName(event.target.value);
                    setFailure("");
                  }}
                  error={failure || undefined}
                  // The window opens to be typed in.
                  // oxlint-disable-next-line jsx-a11y/no-autofocus
                  autoFocus
                />
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("cancel")}
              disabled={isBusy}
              onClick={onClose}
            />
            <Button type="submit" variant="primary" size="md" stretch="auto" label={t("save")} loading={isBusy} />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
