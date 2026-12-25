// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { PinOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { LinkListEditor, isBlank, isComplete } from "@/projectzero/brand/link-list-editor";
import type { TLink } from "@/projectzero/services/branding.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { PinPicker } from "./pin-picker";
import { PinList } from "./pins";
import { departmentHomeService } from "./service";
import type { TDepartmentHome } from "./service";

/** As many of each as the server takes. */
export const MOST = 12;
const ABOUT_LENGTH = 1000;
const EMPTY: TLink = { title_en: "", title_ar: "", url: "" };

/** Where editing begins: the part whose button was pressed. */
export type TFocus = "about" | "links" | "pins";

type Props = {
  home: TDepartmentHome;
  focus: TFocus;
  /** With what the server saved, or nothing when nothing was saved. */
  onDone: (saved?: TDepartmentHome) => void;
};

/**
 * "About", the quick links and the pins of a department, changed in place and saved together. A pin that this manager
 * cannot open is not shown here, and the server keeps it.
 */
export function HomeEditor({ home, focus, onDone }: Props) {
  const { t } = useTranslation();
  const aboutId = useId();
  const pinsId = useId();
  const [about, setAbout] = useState({ en: home.about.en, ar: home.about.ar });
  const [links, setLinks] = useState<TLink[]>(() => {
    const now = home.links.map(({ title, url }) => ({ title_en: title.en, title_ar: title.ar, url }));
    return focus === "links" && now.length === 0 ? [EMPTY] : now;
  });
  const [pins, setPins] = useState(home.pins);
  const [isPicking, setIsPicking] = useState(focus === "pins");
  const [wasTried, setWasTried] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const isFull = pins.length >= MOST;

  const save = async () => {
    setWasTried(true);
    const kept = links.filter((link) => !isBlank(link));
    if (!kept.every(isComplete)) return;
    setIsSaving(true);
    try {
      const saved = await departmentHomeService.save(home.department.id, {
        about: { en: about.en.trim(), ar: about.ar.trim() },
        links: kept,
        pins: pins.map(({ page }) => page.id),
      });
      setToast({ type: "success", title: t("pz-department-home:saved") });
      onDone(saved);
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-department-home:not_saved"),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form
      className="flex flex-col gap-10"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <section className="flex flex-col gap-4" aria-labelledby={aboutId}>
        <SettingsHeading
          variant="h6"
          title={<span id={aboutId}>{t("pz-department-home:about.title")}</span>}
          description={t("pz-department-home:about.help")}
        />
        <div className="grid gap-4 @min-[40rem]:grid-cols-2">
          <TextAreaField
            size="lg"
            rows={5}
            dir="ltr"
            maxLength={ABOUT_LENGTH}
            label={t("pz-department-home:about.en")}
            value={about.en}
            onChange={(event) => setAbout({ ...about, en: event.target.value })}
            // It opens when "Add a description" or "Edit page" is pressed, to be typed in.
            // oxlint-disable-next-line jsx-a11y/no-autofocus
            autoFocus={focus === "about"}
          />
          <TextAreaField
            size="lg"
            rows={5}
            dir="rtl"
            lang="ar"
            maxLength={ABOUT_LENGTH}
            label={t("pz-department-home:about.ar")}
            value={about.ar}
            onChange={(event) => setAbout({ ...about, ar: event.target.value })}
          />
        </div>
      </section>

      <LinkListEditor
        title={t("pz-department-home:links.title")}
        description={t("pz-department-home:links.about")}
        links={links}
        onChange={setLinks}
        showsProblems={wasTried}
        most={MOST}
        isOrdered
      />

      <section className="flex flex-col gap-4" aria-labelledby={pinsId}>
        <SettingsHeading
          variant="h6"
          title={<span id={pinsId}>{t("pz-department-home:pins.title")}</span>}
          description={isFull ? t("pz-department-home:pins.full") : t("pz-department-home:pins.about")}
          control={
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              icon={<PinOutline />}
              label={t("pz-department-home:pins.add")}
              onClick={() => setIsPicking(true)}
              disabled={isFull}
            />
          }
        />
        {isPicking && !isFull && (
          <PinPicker
            departmentId={home.department.id}
            places={home.places}
            pinned={pins}
            onPick={(pin) => setPins([...pins, pin])}
          />
        )}
        {pins.length > 0 && (
          <div className="@container overflow-hidden rounded-xl border border-subtle-1 bg-layer-2">
            <PinList pins={pins} onChange={setPins} />
          </div>
        )}
      </section>

      <div className="flex justify-end gap-2">
        <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={() => onDone()} />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          type="submit"
          label={t("pz-department-home:save")}
          loading={isSaving}
        />
      </div>
    </form>
  );
}
