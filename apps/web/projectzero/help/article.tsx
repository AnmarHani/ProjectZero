// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { findLastIndex } from "lodash-es";
import { observer } from "mobx-react";
import Link from "next/link";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import { helpService } from "@/projectzero/services/help.service";
import type { THelpLink } from "@/projectzero/services/help.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { blocksOf } from "./body";
import type { TPiece } from "./body";
import { HelpClip } from "./help-clip";
import { HelpStill } from "./help-still";

const Pieces = ({ pieces }: { pieces: TPiece[] }) =>
  pieces.map(({ text, isName }, at) =>
    isName ? (
      // It looks like what one has to look for.
      <b
        // oxlint-disable-next-line react/no-array-index-key
        key={at}
        className="inline-block rounded-sm border border-subtle bg-layer-1 px-1.5 py-0.5 font-medium text-primary"
      >
        {text}
      </b>
    ) : (
      text
    )
  );

type Props = {
  articleKey: string;
  /** How another article opens: beside the page, or as a page. */
  renderLink: (link: THelpLink, className: string) => ReactNode;
  /** In the place of an article that is not there, or not for this person. */
  whenMissing: ReactNode;
  /** The page the article leads to was opened. */
  onLeave?: () => void;
};

/** A help article: a picture, the steps, one thing that is good to know, and where to go on. */
export const HelpArticle = observer(function HelpArticle({ articleKey, renderLink, whenMissing, onLeave }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { data, error, mutate } = useSWR(
    user ? ["pz-help-article", user.id, currentLocale, articleKey] : null,
    () => helpService.article(articleKey),
    { revalidateOnFocus: false }
  );

  if ((error as TPzError | undefined)?.code === "not_found") return whenMissing;
  if (error && !data) return <CouldNotLoad title={t("pz-help:could_not_load")} retry={mutate} />;
  if (!data)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="32px" width="70%" />
        <Loader.Item height="220px" width="100%" />
        <Loader.Item height="140px" width="100%" />
      </Loader>
    );

  const blocks = blocksOf(data.body);
  const lastSteps = findLastIndex(blocks, { kind: "steps" });
  const Drawing = DRAWINGS[data.picture as keyof typeof DRAWINGS];

  return (
    <article className="flex flex-col gap-6">
      <header className="flex flex-col gap-1">
        <p className="text-caption-md-medium text-accent-primary">{data.group.title}</p>
        <h2 className="text-h4-semibold text-primary">{data.title}</h2>
      </header>
      {data.clip ? (
        <HelpClip name={data.clip} label={data.title} />
      ) : (
        <HelpStill
          name={data.key}
          label={data.title}
          whenMissing={Drawing && <Picture label={t(`pz-help:drawings.${data.picture}`)}>{Drawing()}</Picture>}
        />
      )}
      {blocks.map((block, at) =>
        block.kind === "steps" ? (
          // oxlint-disable-next-line react/no-array-index-key
          <ol key={at} className="flex flex-col">
            {block.rows.map((pieces, step) => (
              // oxlint-disable-next-line react/no-array-index-key
              <li key={step} className="group/step relative flex gap-3.5 pb-5 last:pb-0">
                <span
                  aria-hidden="true"
                  className="absolute start-3.5 top-7 bottom-0 w-px bg-layer-3 group-last/step:hidden"
                />
                <span
                  aria-hidden="true"
                  className="grid size-7 shrink-0 place-items-center rounded-full bg-accent-subtle text-body-xs-semibold text-accent-primary"
                >
                  {step + 1}
                </span>
                <p className="min-w-0 pt-0.5 text-body-sm-regular leading-relaxed text-primary">
                  <Pieces pieces={pieces} />
                </p>
              </li>
            ))}
          </ol>
        ) : block.kind === "list" ? (
          // oxlint-disable-next-line react/no-array-index-key
          <ul key={at} className="flex list-disc flex-col gap-2.5 ps-5 marker:text-accent-primary">
            {block.rows.map((pieces, row) => (
              // oxlint-disable-next-line react/no-array-index-key
              <li key={row} className="ps-1 text-body-sm-regular leading-relaxed text-secondary">
                <Pieces pieces={pieces} />
              </li>
            ))}
          </ul>
        ) : (
          <div
            // oxlint-disable-next-line react/no-array-index-key
            key={at}
            className={cn("text-body-sm-regular leading-relaxed text-secondary", {
              "border-s-4 border-[#f0a92e] ps-4": lastSteps >= 0 && at > lastSteps,
            })}
          >
            {lastSteps >= 0 && at === lastSteps + 1 && (
              <p className="text-body-xs-semibold text-primary">{t("pz-help:good_to_know")}</p>
            )}
            <p>
              <Pieces pieces={block.pieces} />
            </p>
          </div>
        )
      )}
      {data.page && (
        <div>
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            label={t("pz-help:open_page")}
            onClick={onLeave}
            nativeButton={false}
            render={<Link href={data.page} />}
          />
        </div>
      )}
      {data.related.length > 0 && (
        <section className="flex flex-col gap-1 border-t border-subtle pt-4">
          <h3 className="text-body-xs-semibold text-primary">{t("pz-help:related")}</h3>
          <ul className="-mx-2 flex flex-col">
            {data.related.map((link) => (
              <li key={link.key}>
                {renderLink(
                  link,
                  "block w-full rounded-md px-2 py-1.5 text-start text-body-sm-regular text-accent-primary hover:bg-layer-1"
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  );
});
