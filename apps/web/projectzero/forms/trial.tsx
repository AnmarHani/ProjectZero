// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { LanguageScope, useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import type { TRemote } from "./answer-field-remote";
import { EndScreen } from "./end-screen";
import { pictureUrl } from "./form.service";
import { publicFormService } from "./public.service";
import { FormSheet } from "./sheet";
import type { TAsked, TDefinition, TForm, TLook } from "./types";

type Props = { form: TForm; draft: TDefinition; onClose: () => void };

/** The page of the form as it would be now. It can be filled in, and nothing of it is sent. */
export const Trial = observer(function Trial({ form, draft, onClose }: Props) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const [size, setSize] = useState<"wide" | "phone">("wide");
  const [round, setRound] = useState(0);
  const [isDone, setIsDone] = useState(false);
  const [names, setNames] = useState<Record<string, string>>({});
  const { anonymous, once, copy, change } = form.settings;

  const asked: TAsked & TLook = {
    ...form.look,
    form: draft,
    version: 0,
    keeps: anonymous ? (once ? "that_you_answered" : "nothing") : "name",
    name: user?.display_name ?? "",
    once,
    may_change: change,
    copy_to: copy && user ? user.email : null,
    needs_proof: false,
  };
  const remote = useMemo<TRemote>(
    () => ({
      names,
      onName: (id, name) => setNames((before) => ({ ...before, [id]: name })),
      // A file stays where it is. Only its name is shown.
      upload: async (_question, { name }) => ({ id: `${name}${Date.now()}`, name }),
      findPeople: (query) => publicFormService.people(query).then(({ results }) => results),
      mostBytes: form.most_bytes,
    }),
    [names, form.most_bytes]
  );
  const again = () => {
    setIsDone(false);
    setRound((count) => count + 1);
  };

  return (
    <div className="flex size-full flex-col bg-layer-1">
      <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2 border-b border-subtle bg-surface-1 px-page-x py-2">
        <p className="min-w-0 flex-1 text-body-sm-regular text-secondary">{t("pz-questionnaires:trial.text")}</p>
        <div className="hidden md:block">
          <Tabs variant="contained" value={size} onValueChange={(value) => setSize(value as typeof size)}>
            <TabsList aria-label={t("pz-questionnaires:trial.size")}>
              <Tab value="wide" label={t("pz-questionnaires:trial.wide")} />
              <Tab value="phone" label={t("pz-questionnaires:trial.phone")} />
            </TabsList>
          </Tabs>
        </div>
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-questionnaires:trial.close")}
          onClick={onClose}
        />
      </div>
      <div className="flex min-h-0 flex-1 justify-center">
        <div
          className={cn(
            "size-full",
            size === "phone" &&
              "my-4 h-[min(100%-2rem,812px)] w-[390px] overflow-hidden rounded-3xl border-4 border-strong"
          )}
        >
          <LanguageScope language={draft.language}>
            {isDone ? (
              <EndScreen
                look={asked}
                title={draft.title}
                language={draft.language}
                items={draft.items}
                end={{ ...draft.end, copied: false, may_change: false }}
                action={<Again onClick={again} />}
              />
            ) : (
              <FormSheet
                key={round}
                asked={asked}
                pictureUrl={(picture) => pictureUrl(form.id, picture)}
                remote={remote}
                onSend={async () => {
                  setIsDone(true);
                  return undefined;
                }}
              />
            )}
          </LanguageScope>
        </div>
      </div>
    </div>
  );
});

function Again({ onClick }: { onClick: () => void }) {
  const { t } = useTranslation();
  return (
    <Button variant="secondary" size="lg" stretch="auto" label={t("pz-questionnaires:trial.again")} onClick={onClick} />
  );
}
