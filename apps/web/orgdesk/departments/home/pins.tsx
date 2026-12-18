// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams } from "next/navigation";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { ArrowDownOutline, ArrowUpOutline, LockOutline, PagesOutline, UnpinOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import type { TPin } from "./service";

type Props = {
  pins: TPin[];
  /** While a manager changes the pins. */
  onChange?: (pins: TPin[]) => void;
};

/** Pinned pages as rows of Plane's page list: the name, its project and the last change. */
export function PinList({ pins, onChange }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const move = (index: number, by: -1 | 1) => {
    const moved = [...pins];
    [moved[index], moved[index + by]] = [moved[index + by], moved[index]];
    onChange?.(moved);
  };

  return (
    <ul>
      {pins.map(({ page }, index) => {
        const name = page.name || t("od-department-home:pins.untitled");
        const date = renderFormattedDate(page.updated_at);
        return (
          <li key={page.id} className="border-b border-subtle last:border-b-0">
            <Row className="flex min-h-11 items-center gap-2 py-1.5 hover:bg-layer-transparent-hover">
              <Link
                href={`/${workspaceSlug}/projects/${page.project.id}/pages/${page.id}`}
                className="flex min-w-0 flex-1 items-center gap-2 rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
              >
                <Icon icon={PagesOutline} tint="tertiary" />
                <bdi className="min-w-0 truncate text-body-xs-medium text-primary">{name}</bdi>
                {page.is_private && (
                  <Tooltip label={t("od-department-home:pins.private")}>
                    <span role="img" className="inline-flex shrink-0" aria-label={t("od-department-home:pins.private")}>
                      <Icon icon={LockOutline} tint="placeholder" />
                    </span>
                  </Tooltip>
                )}
                <bdi className="min-w-0 shrink truncate text-caption-md-regular text-tertiary">
                  {page.project.label}
                </bdi>
              </Link>
              {date && (
                <span className="hidden shrink-0 text-caption-md-regular text-tertiary @min-[32rem]:inline">
                  {t("od-department-home:pins.changed", { date })}
                </span>
              )}
              {onChange && (
                <div className="flex shrink-0">
                  <IconButton
                    variant="ghost"
                    size="sm"
                    icon={<Icon icon={ArrowUpOutline} />}
                    aria-label={t("od-department-home:pins.move_up", { name })}
                    disabled={index === 0}
                    onClick={() => move(index, -1)}
                  />
                  <IconButton
                    variant="ghost"
                    size="sm"
                    icon={<Icon icon={ArrowDownOutline} />}
                    aria-label={t("od-department-home:pins.move_down", { name })}
                    disabled={index === pins.length - 1}
                    onClick={() => move(index, 1)}
                  />
                  <IconButton
                    variant="ghost"
                    size="sm"
                    icon={<Icon icon={UnpinOutline} />}
                    aria-label={t("od-department-home:pins.remove", { name })}
                    onClick={() => onChange(pins.filter((_, at) => at !== index))}
                  />
                </div>
              )}
            </Row>
          </li>
        );
      })}
    </ul>
  );
}
