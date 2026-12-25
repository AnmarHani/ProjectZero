// SPDX-License-Identifier: AGPL-3.0-only

import type { CSSProperties } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { HelpOutline, HomeOutline, ProjectsOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import type { TSetupGuide, TSetupStep } from "@/projectzero/services/setup.service";
import { DailyCheckOffer } from "@/projectzero/server/daily-check";
import { useAccess } from "@/projectzero/store/use-access";
import { ProgressRing } from "./progress-ring";

const COLOURS = ["#f0a92e", "var(--bg-accent-primary)", "#58c4bc"];
/** Spread over the page, but the same at every look. */
const PIECES = Array.from({ length: 28 }, (_, n) => ({
  "--pz-x": `${(n * 37) % 100}%`,
  "--pz-wait": `${(n % 7) * 0.12}s`,
  "--pz-turn": `${(n % 2 ? 1 : -1) * (200 + ((n * 53) % 300))}deg`,
  "--pz-colour": COLOURS[n % 3],
}));

type Props = { slug: string; steps: TSetupGuide["steps"]; onStep: (step: TSetupStep) => void };

/** After the last step: what to do next, and what was left for later. */
export const TheEnd = observer(function TheEnd({ slug, steps, onStep }: Props) {
  const { t } = useTranslation();
  const { product_name } = useBrand();
  const { toggleCreateProjectModal } = useCommandPalette();
  const { me } = useAccess();
  const open = steps.filter(({ state }) => state !== "done");
  const card =
    "flex min-w-0 flex-1 flex-col items-start gap-3 rounded-lg border border-subtle bg-surface-1 p-5 text-start transition-colors hover:border-accent-strong";
  const cards = [
    { key: "project", icon: ProjectsOutline, onClick: () => toggleCreateProjectModal(true) },
    { key: "help", icon: HelpOutline, href: `/${slug}/help/` },
    { key: "home", icon: HomeOutline, href: `/${slug}/` },
  ];

  return (
    <div className="relative flex flex-1 flex-col items-center overflow-x-hidden overflow-y-auto bg-accent-subtle px-5 py-12">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
        {PIECES.map((piece) => (
          <span key={piece["--pz-x"]} className="pz-confetti" style={piece as CSSProperties} />
        ))}
      </div>
      <div className="relative m-auto flex w-full max-w-3xl flex-col items-center gap-8">
        <ProgressRing done={1} all={1} className="size-28" />
        <div className="flex flex-col gap-2 text-center">
          <h2 className="text-h2-semibold text-primary">{t("pz-setup:end.title", { product: product_name })}</h2>
          <p className="text-body-md-regular text-secondary">{t("pz-setup:end.about")}</p>
        </div>
        <div className="flex w-full flex-col gap-3 md:flex-row">
          {cards.map(({ key, icon: CardIcon, href, onClick }) => {
            const content = (
              <>
                <CardIcon className="size-6 text-accent-primary" aria-hidden="true" />
                <span className="text-body-md-semibold text-primary">{t(`pz-setup:end.${key}.title`)}</span>
                <span className="text-body-xs-regular text-secondary">{t(`pz-setup:end.${key}.about`)}</span>
              </>
            );
            return href ? (
              <Link key={key} href={href} className={card}>
                {content}
              </Link>
            ) : (
              <button key={key} type="button" onClick={onClick} className={card}>
                {content}
              </button>
            );
          })}
        </div>
        {me?.settings_pages.includes("server") && <DailyCheckOffer />}
        {open.length > 0 && (
          <div className="flex flex-col items-center gap-3">
            <p className="text-body-xs-regular text-secondary">{t("pz-setup:end.later")}</p>
            <ul className="flex flex-wrap justify-center gap-2">
              {open.map(({ key }) => (
                <li key={key}>
                  <button
                    type="button"
                    onClick={() => onStep(key)}
                    className="rounded-full border border-subtle bg-surface-1 px-3.5 py-1.5 text-body-xs-medium text-secondary hover:border-strong"
                  >
                    {t(`pz-setup:steps.${key}.short`)}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
});
