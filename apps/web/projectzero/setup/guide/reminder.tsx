// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { TextButton } from "@makeplane/propel/components/text-button";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { Panel } from "@/projectzero/your-work/panel";
import { setupService } from "@/projectzero/services/setup.service";
import type { TSetupGuide } from "@/projectzero/services/setup.service";
import { ProgressRing } from "./progress-ring";

type Props = { slug: string; guide: TSetupGuide; onChange: (next: Promise<TSetupGuide>) => unknown };

/** On the start page of who runs the organization, while something of it is still to be set up. */
export function SetupReminder({ slug, guide: { steps }, onChange }: Props) {
  const { t } = useTranslation();
  const done = steps.filter(({ state }) => state === "done").length;
  const next = steps.find(({ state }) => state === null) ?? steps.find(({ state }) => state === "skipped");
  return (
    <Panel
      title={t("pz-setup:guide.title")}
      action={
        <TextButton
          variant="secondary"
          size="md"
          label={t("pz-your-work:first_steps.hide")}
          onClick={() => onChange(setupService.hideReminder())}
        />
      }
    >
      <Row className="flex items-center gap-4 py-4">
        <ProgressRing done={done} all={steps.length} className="size-12" />
        <div className="min-w-0 flex-1">
          <p className="text-body-xs-medium text-primary">{t("pz-setup:guide.done_of", { done, all: steps.length })}</p>
          {next && (
            <p className="text-caption-md-regular text-tertiary">
              {t("pz-setup:guide.next", { step: t(`pz-setup:steps.${next.key}.short`) })}
            </p>
          )}
        </div>
        <AnchorButton
          variant="primary"
          size="md"
          label={t("pz-setup:guide.go_on")}
          render={<Link href={`/${slug}/setup/${next ? `?step=${next.key}` : ""}`} />}
        />
      </Row>
    </Panel>
  );
}
