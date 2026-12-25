// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from "@makeplane/propel/components/menu";
import { CopyOutline, DeleteOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { FormDrawing } from "./drawing";
import { formService } from "./form.service";
import type { TFormRow, TPhase } from "./types";
import { useMakeForm, useRefusal, useReloadForms } from "./use-forms";

const DOTS: Record<TPhase, string> = {
  open: "bg-success-primary",
  early: "bg-warning-primary",
  draft: "border border-strong",
  late: "bg-layer-3-selected",
  full: "bg-layer-3-selected",
  closed: "bg-layer-3-selected",
};

export function Phase({ phase }: { phase: TPhase }) {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-1.5 text-body-xs-medium whitespace-nowrap text-secondary">
      <span aria-hidden className={cn("size-2 rounded-full", DOTS[phase])} />
      {t(`pz-questionnaires:phase.${phase}`)}
    </span>
  );
}

/** Asks before a form goes, with everything that people answered. */
export function DeleteForm({
  form,
  onGone,
  onClose,
}: {
  form: Pick<TFormRow, "id" | "name" | "answers">;
  onGone: () => void;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const [isGoing, setIsGoing] = useState(false);
  const remove = async () => {
    setIsGoing(true);
    try {
      await formService.remove(form.id);
      onGone();
    } catch (error) {
      refuse(error);
      setIsGoing(false);
    }
  };
  return (
    <ConfirmDialog
      isOpen
      isSubmitting={isGoing}
      title={t("pz-questionnaires:delete.title", { name: form.name || t("pz-questionnaires:untitled") })}
      content={t("pz-questionnaires:delete.text", { count: form.answers })}
      handleClose={onClose}
      handleSubmit={() => void remove()}
    />
  );
}

export function FormCard({ form, workspaceSlug }: { form: TFormRow; workspaceSlug: string }) {
  const { t } = useTranslation();
  const reload = useReloadForms();
  const { copy, busy } = useMakeForm(workspaceSlug);
  const [isDeleting, setIsDeleting] = useState(false);
  const name = form.name || t("pz-questionnaires:untitled");
  return (
    <article className="group relative flex min-w-0 flex-col overflow-hidden rounded-lg border border-subtle bg-surface-1 transition-colors focus-within:ring-2 focus-within:ring-accent-strong hover:border-strong">
      <FormDrawing {...form} className="border-b border-subtle" />
      <div className="flex min-w-0 flex-1 flex-col gap-2 p-3">
        <div className="flex min-h-7 items-center gap-1">
          <h3 className="min-w-0 flex-1 truncate text-body-sm-semibold text-primary">
            <Link
              // Once people answer, the answers are what one comes for.
              href={`/${workspaceSlug}/forms/${form.id}/${form.answers || !form.can_edit ? "?tab=answers" : ""}`}
              className="outline-none after:absolute after:inset-0"
            >
              <bdi>{name}</bdi>
            </Link>
          </h3>
          <span className="relative z-10 -me-1">
            <Menu>
              <MenuTrigger
                render={
                  <IconButton
                    variant="ghost"
                    size="sm"
                    aria-label={t("pz-questionnaires:list.more", { name })}
                    icon={<Icon icon={MoreHorizontalOutline} tint="tertiary" />}
                  />
                }
              />
              <MenuContent side="bottom" align="end">
                <MenuItem
                  icon={<Icon icon={CopyOutline} />}
                  label={t("pz-questionnaires:list.copy")}
                  disabled={!!busy}
                  onClick={() => void copy(form.id)}
                />
                {form.is_mine && (
                  <>
                    <MenuSeparator />
                    <MenuItem
                      variant="danger"
                      icon={<Icon icon={DeleteOutline} />}
                      label={t("pz-questionnaires:delete.action")}
                      onClick={() => setIsDeleting(true)}
                    />
                  </>
                )}
              </MenuContent>
            </Menu>
          </span>
        </div>
        <div className="mt-auto flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
          <Phase phase={form.state} />
          <span className="text-body-xs-regular text-tertiary">
            {form.state === "draft" && !form.answers
              ? t("pz-questionnaires:list.not_published")
              : t("pz-questionnaires:list.answers", { count: form.answers })}
          </span>
        </div>
        <p className="truncate text-body-xs-regular text-tertiary">
          {form.is_mine
            ? t(`pz-questionnaires:list.who.${form.who}`)
            : t("pz-questionnaires:list.from", { name: form.owner?.display_name ?? "" })}
        </p>
      </div>
      {isDeleting && <DeleteForm form={form} onGone={reload} onClose={() => setIsDeleting(false)} />}
    </article>
  );
}
