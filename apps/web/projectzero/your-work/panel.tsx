// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { TextButton } from "@makeplane/propel/components/text-button";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";

type Props = {
  title: string;
  count?: number;
  /** Beside the title. */
  note?: ReactNode;
  /** At the end of the heading. */
  action?: ReactNode;
  children: ReactNode;
};

/** One part of the overview: a card with a heading and what is in it. */
export function Panel({ title, count, note, action, children }: Props) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      className="@container min-w-0 overflow-hidden rounded-xl border border-subtle-1 bg-layer-2"
    >
      <Row className="flex min-h-12 items-center gap-2 border-b border-subtle py-2">
        <h2 id={id} className="min-w-0 truncate text-body-sm-semibold text-primary">
          {title}
        </h2>
        {!!count && <span className="text-body-xs-medium text-tertiary">{count}</span>}
        {note}
        {action && <div className="ms-auto shrink-0">{action}</div>}
      </Row>
      {children}
    </section>
  );
}

/** One line where rows would be. */
export function PanelText({ children }: { children: ReactNode }) {
  return <Row className="py-4 text-body-xs-regular text-tertiary">{children}</Row>;
}

/** In the place of rows that could not be loaded. */
export function PanelError({ text, retry }: { text: string; retry: () => unknown }) {
  const { t } = useTranslation();
  return (
    <Row className="flex flex-wrap items-center gap-x-3 gap-y-1 py-4 text-body-xs-regular text-tertiary">
      {text}
      <TextButton variant="primary" size="md" label={t("common.retry")} onClick={() => void retry()} />
    </Row>
  );
}

/** Leads from a part of the overview to the tab with all of it. */
export function SeeAll({ href, of }: { href: string; of: string }) {
  const { t } = useTranslation();
  const label = t("pz-your-work:see_all");
  return (
    <AnchorButton
      variant="primary"
      size="md"
      label={label}
      aria-label={`${label}: ${of}`}
      render={<Link href={href} />}
    />
  );
}
