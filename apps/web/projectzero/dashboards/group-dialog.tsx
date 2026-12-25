// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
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
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import { describe } from "./editor/spec";
import { dashboardSections } from "./sections";
import type { TCard, TDashboard } from "./types";

type Props = {
  dashboard: TDashboard;
  group: TCard | null;
  onClose: () => void;
  onSaved: (created: TCard | null) => void;
};

export function GroupDialog({ dashboard, group, onClose, onSaved }: Props) {
  const { t, currentLocale } = useTranslation();
  const [title, setTitle] = useState(group?.title ?? "");
  const [selected, setSelected] = useState(group?.spec.members ?? []);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string>();
  const { ungrouped, sections } = dashboardSections(dashboard.cards);
  const available = [...(sections.find((section) => section.group.id === group?.id)?.widgets ?? []), ...ungrouped];
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (saving || !title.trim()) return;
    const members = available.filter((card) => selected.includes(card.id)).map((card) => card.id);
    const body = { title: title.trim(), spec: { members } };
    setSaving(true);
    try {
      if (group) {
        await dashboardService.updateCard(dashboard.id, group.id, body);
        onSaved(null);
      } else {
        const y = Math.max(0, ...sections.map((section) => section.group.layout.y + 1));
        const layout = { x: 0, y, w: 12, h: 2 };
        onSaved(await dashboardService.addCard(dashboard.id, { ...body, kind: "group", layout }));
      }
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-common:try_again"));
      setSaving(false);
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && !saving && onClose()}>
      <DialogContent size="md">
        <form className="flex min-h-0 flex-1 flex-col" onSubmit={(event) => void submit(event)}>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(group ? "pz-dashboards:sections.edit" : "pz-dashboards:sections.add")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <InputField
                  label={t("pz-dashboards:sections.name")}
                  type="text"
                  size="lg"
                  orientation="vertical"
                  maxLength={255}
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                />
                <fieldset className="min-w-0">
                  <legend className="text-body-sm-medium">{t("pz-dashboards:sections.members")}</legend>
                  <p className="mb-2 text-body-xs-regular text-secondary">
                    {t(available.length ? "pz-dashboards:sections.hint" : "pz-dashboards:sections.none")}
                  </p>
                  <div className="max-h-[40dvh] overflow-y-auto break-words">
                    {available.map((card) => (
                      <CheckboxField
                        key={card.id}
                        id={"member-" + card.id}
                        size="md"
                        label={
                          card.title ||
                          (card.kind === "text"
                            ? t("pz-dashboards:card.kind.text")
                            : describe(card.spec, {}, currentLocale)) ||
                          t(`pz-dashboards:card.kind.${card.kind}`)
                        }
                        checked={selected.includes(card.id)}
                        onCheckedChange={(checked) =>
                          setSelected((before) =>
                            checked ? [...before, card.id] : before.filter((id) => id !== card.id)
                          )
                        }
                      />
                    ))}
                  </div>
                </fieldset>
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
              onClick={onClose}
              disabled={saving}
              label={t("common.cancel")}
            />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={saving}
              disabled={!title.trim()}
              label={t("pz-dashboards:rename.save")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
