// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { useLocation } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Drawer, DrawerBody, DrawerPanel } from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Pill } from "@makeplane/propel/components/pill";
import { TextArea, TextAreaGroup } from "@makeplane/propel/components/text-area";
import { AiStar1Outline, ArrowNarrowRightOutline, CloseOutline, StopOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { appendDictation } from "@/projectzero/ai/dictation";
import { DictationControl } from "@/projectzero/ai/dictation-control";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { examplesFor } from "./chips";
import { LatestRun } from "./latest-run";
import { AssistantMessage } from "./message";

/** Tells a screen reader that somebody works on it, and then the whole answer. Piece by piece it could not follow. */
const AssistantStatus = observer(function AssistantStatus() {
  const { last, isBusy } = useProjectZero().assistant;
  const { t } = useTranslation();

  const spoken = () => {
    if (!last) return "";
    const { status, help, text, plan, error, isStopped } = last.answer;
    const count = plan?.steps.length ?? 0;
    if (isBusy) return count ? t("pz-assistant:arrived", { n: count }) : t("pz-assistant:waiting", { seconds: 0 });
    return [
      isStopped && t("pz-assistant:stopped", { seconds: last.seconds, count }),
      text,
      last.answer.clarify && t(`pz-assistant:clarify.${last.answer.clarify.reason}`),
      help && `${t("pz-assistant:from_help")} ${help.title}. ${help.body}`,
      help === null && t("pz-assistant:no_help_no_contact"),
      error?.message || (status === "failed" && t("pz-assistant:failed")),
      !isStopped && count > 0 && t("pz-assistant:proposed", { count }),
    ]
      .filter(Boolean)
      .join(" ");
  };
  return (
    <p role="status" className="sr-only">
      {spoken()}
    </p>
  );
});

/** The assistant beside the page. The page stays usable, so a press outside does not close it. */
export const AssistantPanel = observer(function AssistantPanel() {
  const { assistant } = useProjectZero();
  const { currentWorkspace } = useWorkspace();
  const { product_name } = useBrand();
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const { open, messages, last, isBusy, proposed, draft, refusal, meta } = assistant;
  // A text area. Propel's types call it an input.
  const field = useRef<HTMLInputElement>(null);

  // Some buttons go when they are pressed. The keyboard then stays in the panel, and Escape closes it.
  const panel = useRef<HTMLDivElement>(null);
  const keepFocus = () =>
    requestAnimationFrame(() => {
      const { activeElement } = document;
      if (activeElement === document.body || activeElement?.matches(":disabled")) panel.current?.focus();
    });

  // The newest line stays in view, unless the person has scrolled up to read.
  const body = useRef<HTMLDivElement>(null);
  const follows = useRef(true);
  useLayoutEffect(() => {
    if (body.current && follows.current) body.current.scrollTop = body.current.scrollHeight;
  }, [last]);

  const choices = last?.answer.clarify;
  const [dismissed, setDismissed] = useState<typeof last>();
  const answeringTitle = choices?.reason === "title" && dismissed !== last;
  const review = useRef<HTMLButtonElement>(null);
  const wasBusy = useRef(isBusy);
  useEffect(() => {
    if (wasBusy.current && !isBusy && open) {
      if (choices) field.current?.focus();
      else if (proposed > 0) review.current?.focus();
    }
    wasBusy.current = isBusy;
  }, [isBusy, open, proposed, choices]);

  const send = () => {
    follows.current = true;
    if (answeringTitle && draft.trim()) {
      assistant.ask(
        t(choices.personal ? "pz-assistant:clarify.personal_named" : "pz-assistant:clarify.task_named", {
          title: draft.trim(),
        }),
        "do",
        draft
      );
    } else assistant.ask(draft);
  };

  return (
    <Drawer
      open={open}
      swipeDirection={document.dir === "rtl" ? "left" : "right"}
      disablePointerDismissal
      onOpenChange={(_open, { reason, cancel }) => (reason === "swipe" ? assistant.close() : cancel())}
    >
      <DrawerPanel
        variant="overlay"
        side="end"
        size="sm"
        role="complementary"
        aria-label={t("pz-assistant:title")}
        data-assistant-panel
        data-prevent-outside-click
        data-own-escape
        ref={panel}
        // On a phone the keyboard would hide the examples.
        initialFocus={() => (matchMedia("(pointer: coarse)").matches ? panel.current : field.current)}
        onClick={keepFocus}
        onKeyDown={(event) => {
          if (event.key !== "Escape" || event.nativeEvent.isComposing) return;
          // What lies behind the panel closes with the same key.
          event.stopPropagation();
          assistant.close();
        }}
      >
        {/* Tab goes from the field through the plan and the conversation to the header. */}
        <footer className="order-4 -mx-4 flex shrink-0 flex-col gap-1.5 border-t border-subtle px-4 pt-3 max-md:[--control-height-md:2.75rem]">
          {refusal && (
            <p role="alert" className="text-caption-md-regular text-danger-primary">
              {refusal}
            </p>
          )}
          {answeringTitle && (
            <div className="flex items-center justify-between gap-2 text-body-xs-medium text-secondary">
              {t("pz-assistant:clarify.title")}
              <Button
                size="sm"
                variant="ghost"
                stretch="auto"
                label={t("cancel")}
                onClick={() => {
                  setDismissed(last);
                  field.current?.focus();
                }}
              />
            </div>
          )}
          <TextAreaGroup
            resize="none"
            render={
              <div className="p-1 [&_textarea]:px-2 [&_textarea]:py-1.5 max-md:[&_textarea]:py-3 [&>button]:self-end" />
            }
          >
            <TextArea
              ref={field}
              size="lg"
              surface="inline"
              autoResize
              rows={1}
              maxRows={4}
              dir={draft ? "auto" : undefined}
              aria-label={t("pz-assistant:field")}
              placeholder={t("pz-assistant:field")}
              value={draft}
              onChange={(event) => assistant.setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
                event.preventDefault();
                send();
              }}
            />
            {isBusy ? (
              <IconButton
                variant="secondary"
                size="md"
                aria-label={t("pz-ai:stop")}
                // The second press of a double click on "Send" lands here.
                onClick={({ detail }) => detail < 2 && assistant.stop()}
                icon={<Icon icon={StopOutline} />}
              />
            ) : (
              <IconButton
                variant="primary"
                size="md"
                aria-label={t("pz-assistant:send")}
                disabled={!draft.trim()}
                onClick={send}
                icon={<Icon icon={<ArrowNarrowRightOutline className="rtl:rotate-180" />} />}
              />
            )}
          </TextAreaGroup>
          {open && !isBusy && (
            <DictationControl onText={(text) => assistant.setDraft(appendDictation(assistant.draft, text))} />
          )}
          <p className="text-caption-sm-regular text-tertiary">{t("pz-assistant:in_this_tab")}</p>
        </footer>

        {proposed > 0 && !isBusy && (
          <div className="order-3 -mx-4 -mb-3 flex shrink-0 flex-col items-start gap-2 border-t border-subtle px-4 pt-3 max-md:[--control-height-md:2.75rem]">
            <p className="text-body-xs-regular text-secondary">{t("pz-assistant:proposed", { count: proposed })}</p>
            <Button
              ref={review}
              size="md"
              variant="primary"
              stretch="auto"
              label={t("pz-assistant:review")}
              onClick={assistant.review}
            />
          </div>
        )}

        <DrawerBody
          render={
            <div
              ref={body}
              inert={assistant.isReviewing}
              tabIndex={0}
              className="vertical-scrollbar order-2 -mx-4 -my-6 scrollbar-sm p-4"
              onScroll={({ currentTarget: { scrollTop, scrollHeight, clientHeight } }) => {
                follows.current = scrollHeight - scrollTop - clientHeight < 24;
              }}
            />
          }
        >
          <LatestRun />
          {last && (
            <div role="log" aria-live="off" aria-label={t("pz-assistant:conversation")} className="flex flex-col gap-6">
              {messages.map((message) => (
                <AssistantMessage key={message.id} message={message} isLast={message === last} />
              ))}
            </div>
          )}
          {(!last || (choices && choices.reason !== "title")) && (
            <div className="mt-2 flex flex-col items-start gap-3">
              {!last && <p className="text-body-xs-regular text-secondary">{t("pz-assistant:empty")}</p>}
              {examplesFor(pathname, choices?.actions ?? meta?.actions ?? []).map((example) => {
                const text = t(`pz-assistant:example.${example}`);
                return (
                  <Pill
                    key={example}
                    size="md"
                    label={text}
                    onClick={() => {
                      assistant.setDraft(text);
                      field.current?.focus();
                    }}
                  />
                );
              })}
              {choices?.actions.includes("item.create") && (
                <p className="text-body-xs-regular text-secondary">{t("pz-assistant:clarify.project")}</p>
              )}
              {meta?.speed === "slow" && meta.plan_seconds && (
                <p className="text-caption-md-regular text-tertiary">
                  {t("pz-assistant:slow_server", { minutes: Math.max(1, Math.round(meta.plan_seconds / 60)) })}
                </p>
              )}
            </div>
          )}
        </DrawerBody>

        <header className="order-1 -mx-4 -mt-1 flex shrink-0 flex-col gap-1.5 border-b border-subtle px-4 pb-3 max-md:[--control-height-sm:2.75rem]">
          <div className="flex items-center gap-2">
            <AiStar1Outline className="size-4.5 shrink-0 text-accent-primary" aria-hidden="true" />
            <h2 className="me-auto text-body-sm-semibold text-primary">{t("pz-assistant:title")}</h2>
            {last && (
              <Button
                size="sm"
                variant="ghost"
                stretch="auto"
                label={t("pz-assistant:new")}
                onClick={() => {
                  assistant.newConversation();
                  field.current?.focus();
                }}
              />
            )}
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("close")}
              onClick={assistant.close}
              icon={<Icon icon={CloseOutline} />}
            />
          </div>
          <p className="text-caption-md-regular text-tertiary">
            {t("pz-assistant:lead", { organization: currentWorkspace?.name ?? product_name })}
          </p>
        </header>

        <AssistantStatus />
      </DrawerPanel>
    </Drawer>
  );
});
