// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { AddOutline, ArrowDownOutline, ArrowUpOutline, DeleteOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import type { TLink } from "@/projectzero/services/branding.service";
import type { TSide } from "@/projectzero/ai/fill";

const MOST = 8;
const EMPTY: TLink = { title_en: "", title_ar: "", url: "" };

const hasTitle = ({ title_en, title_ar }: TLink) => !!(title_en.trim() || title_ar.trim());
const hasAddress = ({ url }: TLink) => URL.canParse(url) && url.startsWith("https://");

/** A row nobody has typed in is not a link. It is left out when the form is saved. */
export const isBlank = ({ title_en, title_ar, url }: TLink) => !(title_en + title_ar + url).trim();
export const isComplete = (link: TLink) => hasTitle(link) && hasAddress(link);
const nameOf = ({ title_en, title_ar }: TLink, index: number) => title_en || title_ar || index + 1;

type Props = {
  title: string;
  description: string;
  links: TLink[];
  onChange: (links: TLink[]) => void;
  /** After an attempt to save, so nobody is corrected while typing. */
  showsProblems: boolean;
  /** Whether the Translate button filled in this title and nobody has changed it since. */
  proposed?: (index: number, side: TSide) => boolean;
  /** How many links there may be. */
  most?: number;
  /** Each link can be moved up and down. */
  isOrdered?: boolean;
};

/** Links with a title in English, in Arabic or in both, in the order people see them. */
export function LinkListEditor({
  title,
  description,
  links,
  onChange,
  showsProblems,
  proposed,
  most = MOST,
  isOrdered,
}: Props) {
  const { t } = useTranslation();
  const mark = (index: number, side: TSide) => (proposed?.(index, side) ? t("pz-ai:fill.proposed") : undefined);
  const id = useId();
  const change = (index: number, values: Partial<TLink>) =>
    onChange(links.map((link, at) => (at === index ? { ...link, ...values } : link)));
  const move = (index: number, by: -1 | 1) => {
    const moved = [...links];
    [moved[index], moved[index + by]] = [moved[index + by], moved[index]];
    onChange(moved);
  };

  return (
    <section className="flex flex-col gap-4" aria-labelledby={id}>
      <SettingsHeading
        variant="h6"
        title={<span id={id}>{title}</span>}
        description={description}
        control={
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            icon={<AddOutline />}
            label={t("pz-branding:links.add")}
            onClick={() => onChange([...links, EMPTY])}
            disabled={links.length >= most}
          />
        }
      />
      {links.length > 0 && (
        <ul className="flex flex-col gap-4">
          {links.map((link, index) => {
            const isChecked = showsProblems && !isBlank(link);
            return (
              // The rows have no identity of their own, and each field shows what is in the list.
              // oxlint-disable-next-line react/no-array-index-key
              <li key={index} className="flex items-start gap-2">
                <div className="grid min-w-0 flex-1 gap-2 @min-[40rem]:grid-cols-3">
                  <InputField
                    size="md"
                    orientation="vertical"
                    dir="ltr"
                    maxLength={80}
                    label={t("pz-branding:links.title_en")}
                    value={link.title_en}
                    onChange={(event) => change(index, { title_en: event.target.value })}
                    error={isChecked && !hasTitle(link) ? t("pz-branding:links.title_needed") : undefined}
                    hint={mark(index, "en")}
                  />
                  <InputField
                    size="md"
                    orientation="vertical"
                    dir="rtl"
                    lang="ar"
                    maxLength={80}
                    label={t("pz-branding:links.title_ar")}
                    value={link.title_ar}
                    onChange={(event) => change(index, { title_ar: event.target.value })}
                    hint={mark(index, "ar")}
                  />
                  <InputField
                    size="md"
                    orientation="vertical"
                    type="url"
                    dir="ltr"
                    maxLength={500}
                    placeholder="https://"
                    label={t("pz-branding:links.address")}
                    value={link.url}
                    onChange={(event) => change(index, { url: event.target.value.trim() })}
                    error={isChecked && !hasAddress(link) ? t("pz-branding:links.address_needed") : undefined}
                  />
                </div>
                <div className="flex pt-6">
                  {isOrdered && (
                    <>
                      <IconButton
                        variant="ghost"
                        size="md"
                        icon={<Icon icon={ArrowUpOutline} />}
                        aria-label={t("pz-branding:links.move_up", { title: nameOf(link, index) })}
                        disabled={index === 0}
                        onClick={() => move(index, -1)}
                      />
                      <IconButton
                        variant="ghost"
                        size="md"
                        icon={<Icon icon={ArrowDownOutline} />}
                        aria-label={t("pz-branding:links.move_down", { title: nameOf(link, index) })}
                        disabled={index === links.length - 1}
                        onClick={() => move(index, 1)}
                      />
                    </>
                  )}
                  <IconButton
                    variant="ghost"
                    size="md"
                    icon={<Icon icon={DeleteOutline} />}
                    aria-label={t("pz-branding:links.remove", { title: nameOf(link, index) })}
                    onClick={() => onChange(links.filter((_, at) => at !== index))}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
