// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, useCallback, useContext, useRef, useState } from "react";
import type { ReactNode } from "react";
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
import { SelectField } from "@makeplane/propel/components/select-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useReason } from "@/projectzero/components/reason-dialog";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { placeService } from "@/projectzero/services/place.service";
import type { TMove, TMovePreview, TStatusMap } from "@/projectzero/services/place.service";
import { useReloadAccess } from "@/projectzero/store/use-access";
import { SearchSelect } from "@/projectzero/components/search-select";
import { MoveLabels, MoveLists } from "./move-lists";
import { missingDestination, needsConfirmation, nodeOf, spotOf, targetsOf } from "./tree";
import type { TSpot } from "./tree";
import { useTree } from "./use-tree";

type Choice = {
  id: string;
  selected?: TStatusMap;
  to?: TMove;
  preview?: TMovePreview;
  error?: string;
  changed?: boolean;
  loading?: boolean;
};
type Open = (id: string, drop?: TMove) => void;
const MoveContext = createContext<Open>(() => {});
export const useMoveDialog = () => useContext(MoveContext);
const keyOf = (to: TMove) => to.folder ?? to.department ?? "shared";

/** One dialog per sidebar. The menu can unmount as soon as the person chooses Move. */
export function MoveProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const { tree } = useTree();
  const reload = useReloadAccess();
  const { withReason, reasonDialog } = useReason();
  const [choice, setChoice] = useState<Choice>();
  const [saving, setSaving] = useState(false);
  const request = useRef(0);
  const node = tree && choice && nodeOf(tree, choice.id);
  const source = tree && choice && spotOf(tree, choice.id);
  const targets = tree && choice ? targetsOf(tree, choice.id).filter(({ isHere }) => !isHere) : [];
  const label = useCallback(
    (spot: TSpot) =>
      [spot.department?.label, spot.folder?.label].filter(Boolean).join(" / ") || t("pz-places:no_department"),
    [t]
  );
  const close = useCallback(() => {
    request.current++;
    setChoice(undefined);
  }, []);

  const submit = useCallback(
    async (to: TMove, preview: TMovePreview, selected?: TStatusMap) => {
      setSaving(true);
      try {
        const moved = await withReason(async (reason) => {
          await placeService.move(to, preview.token, reason, selected);
          return true;
        });
        if (!moved) return;
        close();
        void reload();
        const target = tree && targetsOf(tree, to.id).find((item) => keyOf(item.move) === keyOf(to));
        setToast({
          type: "success",
          title: t("pz-places:move.done", {
            name: target ? label(target.spot) : t("pz-places:no_department"),
            gain: preview.gain_people,
            lose: preview.lose_people,
          }),
        });
      } catch (error) {
        const refusal = error as TPzError;
        if (refusal.code === "preview_changed" && typeof refusal.details.token === "string") {
          setChoice({ id: to.id, to, preview: refusal.details as TMovePreview, changed: true });
        } else {
          setChoice({ id: to.id, to, preview, selected, error: refusal.message || t("pz-common:try_again") });
        }
      } finally {
        setSaving(false);
      }
    },
    [tree, close, reload, t, label, withReason]
  );

  const choose = useCallback(
    async (to: TMove, drop = false) => {
      const current = ++request.current;
      if (!drop) setChoice({ id: to.id, to, loading: true });
      try {
        const preview = await placeService.preview(to);
        // Switching targets or closing the dialog must invalidate late replies.
        if (request.current !== current) return;
        if (drop && !needsConfirmation(preview)) await submit(to, preview);
        else setChoice({ id: to.id, to, preview });
      } catch (error) {
        if (request.current === current)
          setChoice({ id: to.id, to, error: (error as TPzError).message || t("pz-common:try_again") });
      }
    },
    [submit, t]
  );

  const open = useCallback<Open>(
    (id, drop) => {
      if (saving) return;
      if (drop) void choose(drop, true);
      else {
        request.current++;
        setChoice({ id });
      }
    },
    [saving, choose]
  );

  return (
    <MoveContext.Provider value={open}>
      {children}
      {choice && node && source && (
        <Dialog open onOpenChange={(visible) => !visible && !saving && close()}>
          <DialogContent size="xl">
            <DialogMain>
              <DialogHeader>
                <DialogHeading>
                  <DialogTitle>{t("pz-places:move.title", { name: node.label })}</DialogTitle>
                </DialogHeading>
              </DialogHeader>
              <DialogBody>
                <div className="flex flex-col gap-4 text-body-sm-regular" data-move-preview>
                  <p className="text-secondary">{t("pz-places:move.about")}</p>
                  <div className="grid items-end gap-3 sm:grid-cols-2">
                    <p className="py-2 wrap-anywhere">{t("pz-places:move.from", { name: label(source) })}</p>
                    <SearchSelect
                      label={t("pz-places:move_to")}
                      placeholder={t("pz-places:move.choose")}
                      disabled={saving}
                      value={choice.to ? keyOf(choice.to) : ""}
                      onChange={(key) => {
                        const next = targets.find(({ move }) => keyOf(move) === key);
                        if (next) void choose(next.move);
                      }}
                      options={targets.map(({ spot, move }) => ({ value: keyOf(move), label: label(spot) }))}
                    />
                  </div>
                  {choice.loading && <p role="status">{t("pz-places:move.loading")}</p>}
                  {choice.error && (
                    <div role="alert" className="flex items-center gap-3 text-danger-primary">
                      {choice.error}
                      {!choice.preview && (
                        <Button
                          variant="secondary"
                          stretch="auto"
                          size="sm"
                          label={t("common.retry")}
                          onClick={() => choice.to && void choose(choice.to)}
                        />
                      )}
                    </div>
                  )}
                  {choice.changed && (
                    <p role="alert" className="rounded-md bg-warning-subtle p-3 text-warning-primary">
                      {t("pz-places:move.changed")}
                    </p>
                  )}
                  {choice.preview && (
                    <>
                      {choice.preview.statuses && (
                        <fieldset disabled={saving} className="flex min-w-0 flex-col gap-2">
                          <legend className="mb-2 text-body-sm-medium">
                            {t("pz-places:move.statuses", { name: choice.preview.statuses.set.label })}
                          </legend>
                          {choice.preview.statuses.map.map(({ project, from, to, items }) => (
                            <div
                              key={project.id + from.id}
                              className="grid min-w-0 items-center gap-1 text-body-xs-medium sm:grid-cols-2"
                            >
                              <span className="wrap-anywhere">
                                {node.kind === "folder" && (
                                  <>
                                    <bdi>{project.label}</bdi> ·{" "}
                                  </>
                                )}
                                <bdi>{from.label}</bdi> · {t("pz-places:move.items", { count: items })}
                              </span>
                              <SelectField
                                size="lg"
                                width="fit"
                                aria-label={t("pz-places:move.status_for", { name: from.label })}
                                placeholder={t("pz-places:move.chooseStatus")}
                                disabled={saving}
                                value={choice.selected?.[project.id]?.[from.id] ?? to?.id ?? null}
                                onValueChange={(status) =>
                                  status &&
                                  setChoice({
                                    ...choice,
                                    selected: {
                                      ...choice.selected,
                                      [project.id]: { ...choice.selected?.[project.id], [from.id]: status },
                                    },
                                  })
                                }
                                options={(choice.preview?.statuses?.options ?? []).map((option) => ({
                                  value: option.id,
                                  label: option.label,
                                }))}
                              />
                            </div>
                          ))}
                        </fieldset>
                      )}
                      {choice.preview.labels && (
                        <MoveLabels labels={choice.preview.labels} folder={node.kind === "folder"} />
                      )}
                      <div aria-live="polite">
                        <MoveLists preview={choice.preview} />
                      </div>
                      <p className="text-body-xs-regular text-secondary">
                        {t(node.kind === "type" ? "pz-places:move.types" : "pz-places:move.rights")}{" "}
                        {(choice.preview.gain_people > 0 || choice.preview.lose_people > 0) &&
                          choice.preview.told.length > 0 &&
                          t("pz-places:move.notify")}
                      </p>
                    </>
                  )}
                </div>
              </DialogBody>
            </DialogMain>
            <DialogActions>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("common.cancel")}
                disabled={saving}
                onClick={close}
              />
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-places:move.confirm." + node.kind)}
                disabled={
                  !choice.preview ||
                  Boolean(choice.preview.statuses && missingDestination(choice.preview.statuses, choice.selected)) ||
                  !targets.some(({ move }) => choice.to && keyOf(move) === keyOf(choice.to)) ||
                  saving
                }
                loading={saving}
                onClick={() => choice.to && choice.preview && void submit(choice.to, choice.preview, choice.selected)}
              />
            </DialogActions>
          </DialogContent>
        </Dialog>
      )}
      {reasonDialog}
    </MoveContext.Provider>
  );
}
