// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useMemo, useState } from "react";
import { debounce } from "lodash-es";
import { observer } from "mobx-react";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import {
  Drawer,
  DrawerBody,
  DrawerHeader,
  DrawerHeaderActions,
  DrawerPanel,
} from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Input } from "@makeplane/propel/components/input";
import { TextArea } from "@makeplane/propel/components/text-area";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import {
  AddOutline,
  ClockOutline,
  CloseOutline,
  DeleteOutline,
  DueDateOutline,
  MovePageOutline,
  PriorityOutline,
  RepeatOutline,
} from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { cn, getDate, getIssueDueDateClassName, renderFormattedPayloadDate } from "@plane/utils";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { PrioritySelect } from "@/components/dropdowns/priority/priority-select";
import { useUserProfile } from "@/hooks/store/user";
import type { TChecklistEntry, TPersonalTask, TPersonalTaskChange } from "@/projectzero/services/personal-task.service";
import { ReminderSelect } from "./reminder";
import { RepeatDetails, RepeatSelect } from "./repeat";

type Props = {
  task: TPersonalTask;
  onClose: () => void;
  onChange: (values: TPersonalTaskChange) => void;
  onDelete: () => void;
  onMove?: () => void;
};

/** Everything about one task. There is no save button: a change is saved a moment after the last key. */
export const PersonalTaskDrawer = observer(function PersonalTaskDrawer(props: Props) {
  const { task, onClose, onChange, onDelete, onMove } = props;
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  const isDone = !!task.done_at;
  const [draft, setDraft] = useState({ title: task.title, notes: task.notes });
  const [entries, setEntries] = useState(() => task.checklist.map((entry) => ({ ...entry, id: crypto.randomUUID() })));
  const [newEntry, setNewEntry] = useState("");

  const saveSoon = useMemo(() => debounce(onChange, 700), [onChange]);
  // Closing the drawer saves what is still waiting.
  useEffect(() => () => void saveSoon.flush(), [saveSoon]);

  const save = (next: typeof draft, checklist: TChecklistEntry[]) =>
    saveSoon({
      // A task keeps its last title while the field is empty.
      ...(next.title.trim() ? { title: next.title.trim() } : {}),
      notes: next.notes,
      checklist: checklist.filter(({ text }) => text.trim()).map(({ text, done }) => ({ text: text.trim(), done })),
    });

  const write = (values: Partial<typeof draft>) => {
    const next = { ...draft, ...values };
    setDraft(next);
    save(next, entries);
  };

  const writeChecklist = (next: typeof entries) => {
    setEntries(next);
    save(draft, next);
  };

  const addEntry = (event: React.FormEvent) => {
    event.preventDefault();
    if (!newEntry.trim()) return;
    writeChecklist([...entries, { id: crypto.randomUUID(), text: newEntry.trim(), done: false }]);
    setNewEntry("");
  };

  return (
    <Drawer open swipeDirection="right" onOpenChange={(open) => !open && onClose()}>
      <DrawerPanel variant="overlay" side="end" size="sm" aria-label={task.title}>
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
          <DrawerHeaderActions side="end">
            {onMove && (
              <IconButton
                variant="ghost"
                size="sm"
                aria-label={t("pz-personal:move.title")}
                onClick={onMove}
                icon={<Icon icon={MovePageOutline} />}
              />
            )}
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("common.delete")}
              onClick={onDelete}
              icon={<Icon icon={DeleteOutline} />}
            />
          </DrawerHeaderActions>
        </DrawerHeader>
        <DrawerBody render={<div className="vertical-scrollbar scrollbar-sm" />}>
          <div className="flex flex-col gap-6 pb-6">
            <div className="flex flex-col gap-3">
              <TextArea
                size="xl"
                surface="inline"
                autoResize
                rows={1}
                maxLength={255}
                dir="auto"
                aria-label={t("pz-personal:title")}
                aria-invalid={!draft.title.trim()}
                value={draft.title}
                onChange={(event) => write({ title: event.target.value.replace(/\n/g, " ") })}
              />
              <div className="flex flex-col gap-1">
                <SidebarPropertyListItem icon={DueDateOutline} label={t("common.order_by.due_date")}>
                  <DateSelect
                    value={getDate(task.due_on) ?? null}
                    onChange={(date) => onChange({ due_on: renderFormattedPayloadDate(date) ?? null })}
                    placeholder={t("common.none")}
                    tooltipHeading={t("common.order_by.due_date")}
                    weekStartsOn={profile?.start_of_the_week}
                    variant="select-ghost-md"
                    className={cn("h-8", !isDone && getIssueDueDateClassName(task.due_on, "unstarted"))}
                    clearable
                  />
                </SidebarPropertyListItem>
                <SidebarPropertyListItem icon={PriorityOutline} label={t("common.priority")}>
                  <PrioritySelect
                    value={task.priority}
                    onChange={(priority) => onChange({ priority })}
                    variant="select-ghost-md"
                    className="h-8"
                  />
                </SidebarPropertyListItem>
                <SidebarPropertyListItem icon={ClockOutline} label={t("pz-personal:reminder.title")}>
                  <ReminderSelect
                    value={task.remind_at}
                    onChange={(remind_at) => onChange({ remind_at })}
                    disabled={isDone}
                  />
                </SidebarPropertyListItem>
                <SidebarPropertyListItem icon={RepeatOutline} label={t("pz-personal:repeat.title")}>
                  <RepeatSelect value={task.repeat} onChange={(repeat) => onChange({ repeat })} disabled={isDone} />
                </SidebarPropertyListItem>
                {task.repeat && !isDone && (
                  <div className="ps-5.5 pb-2">
                    <RepeatDetails value={task.repeat} onChange={(repeat) => onChange({ repeat })} />
                  </div>
                )}
              </div>
            </div>

            <section className="flex flex-col gap-1" aria-label={t("pz-personal:checklist")}>
              <h3 className="text-body-xs-medium text-secondary">{t("pz-personal:checklist")}</h3>
              {entries.map((entry) => {
                const set = (values: Partial<TChecklistEntry>) =>
                  writeChecklist(entries.map((other) => (other === entry ? { ...entry, ...values } : other)));
                return (
                  <div key={entry.id} className="group/entry flex items-center gap-2">
                    <Checkbox
                      checked={entry.done}
                      onCheckedChange={(done) => set({ done })}
                      aria-label={t("pz-personal:mark_done", { title: entry.text })}
                    />
                    <Input
                      size="md"
                      type="text"
                      dir="auto"
                      maxLength={255}
                      aria-label={t("pz-personal:checklist_entry")}
                      value={entry.text}
                      onChange={(event) => set({ text: event.target.value })}
                    />
                    <IconButton
                      variant="ghost"
                      size="sm"
                      aria-label={t("pz-personal:remove_entry", { title: entry.text })}
                      onClick={() => writeChecklist(entries.filter((other) => other !== entry))}
                      icon={<Icon icon={CloseOutline} />}
                    />
                  </div>
                );
              })}
              {entries.length < 100 && (
                <form onSubmit={addEntry} className="flex items-center gap-2">
                  <span className="grid size-4 shrink-0 place-items-center text-placeholder">
                    <AddOutline className="size-3.5" aria-hidden="true" />
                  </span>
                  <Input
                    size="md"
                    type="text"
                    // An empty field follows the page, so its hint stands at the start of the line.
                    dir={newEntry ? "auto" : undefined}
                    maxLength={255}
                    aria-label={t("pz-personal:add_entry")}
                    placeholder={t("pz-personal:add_entry")}
                    value={newEntry}
                    onChange={(event) => setNewEntry(event.target.value)}
                    onBlur={addEntry}
                  />
                </form>
              )}
            </section>

            <TextAreaField
              size="lg"
              autoResize
              dir={draft.notes ? "auto" : undefined}
              label={t("pz-personal:notes")}
              maxLength={20_000}
              value={draft.notes}
              onChange={(event) => write({ notes: event.target.value })}
            />
          </div>
        </DrawerBody>
      </DrawerPanel>
    </Drawer>
  );
});
