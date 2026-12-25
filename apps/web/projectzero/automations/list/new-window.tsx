// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { useNavigate } from "react-router";
import useSWR from "swr";
import { AddOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { Frame } from "../flow/fields/frame";
import { OneOf } from "../flow/fields/pick";
import type { Kinds } from "../flow/graph";
import { Window } from "../flow/window";
import { placeOf, type Choice, type Example, type Place } from "../model";
import { automation } from "../service";
import { Drawing } from "./drawing";

type Props = {
  workspaceSlug: string;
  places: Choice[];
  /** The place that the list is about at the moment. */
  initial: string;
  kinds: Kinds;
  close: () => void;
};
const NOTHING = "nothing";
const sortOf = (place: Place) =>
  "project" in place
    ? ("project" as const)
    : "department" in place
      ? ("department" as const)
      : ("organization" as const);

/** Where a new automation begins: with an example, which is changed on the canvas, or with nothing. */
export const NewWindow = observer(function NewWindow({ workspaceSlug, places, initial, kinds, close }: Props) {
  const { t, currentLocale } = useTranslation();
  const navigate = useNavigate();
  const { data: user } = useUser();
  const [scope, setScope] = useState(initial || places[0].id);
  const [making, setMaking] = useState<string | null>(null);
  const [error, setError] = useState("");
  const {
    data,
    error: missing,
    mutate,
  } = useSWR(user ? ["pz-automation-examples", user.id, currentLocale] : null, automation.examples, {
    revalidateOnFocus: false,
    shouldRetryOnError: false,
  });
  const place = placeOf(scope);
  const fitting = data?.filter((example) => example.places.includes(sortOf(place)));
  const make = async (example?: Example) => {
    if (making) return;
    setMaking(example?.key ?? NOTHING);
    setError("");
    try {
      const flow = await automation.create(
        place,
        example ? { name: example.title, example: example.key } : { name: t("pz-automation:untitled") }
      );
      void navigate(`/${workspaceSlug}/automations/${flow.id}/`);
    } catch (problem) {
      setError((problem as TPzError).message || t("pz-common:try_again"));
      setMaking(null);
    }
  };
  return (
    <Window
      size="xl"
      title={t("pz-automation:new")}
      about={t("pz-automation:new_about")}
      busy={!!making}
      error={error}
      close={close}
    >
      {places.length > 1 && (
        <div className="max-w-sm">
          <Frame id="pz-new-place" label={t("pz-automation:place")}>
            <OneOf label={t("pz-automation:place")} value={scope} options={places} onChange={setScope} />
          </Frame>
        </div>
      )}
      {missing ? (
        <CouldNotLoad title={t("pz-automation:examples_failed")} retry={mutate} />
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <li>
            <Card
              title={t("pz-automation:from_nothing")}
              text={t("pz-automation:from_nothing_about")}
              isBusy={making === NOTHING}
              choose={() => void make()}
            >
              <span className="grid size-9 place-items-center rounded-full border border-dashed border-strong text-secondary">
                <AddOutline aria-hidden="true" className="size-4" />
              </span>
            </Card>
          </li>
          {fitting?.map((example) => (
            <li key={example.key}>
              <Card
                title={example.title}
                text={example.text}
                isBusy={making === example.key}
                choose={() => void make(example)}
              >
                <Drawing graph={example.graph} kinds={kinds} />
              </Card>
            </li>
          ))}
          {!data &&
            [1, 2, 3, 4, 5].map((n) => (
              <li key={n}>
                <Loader>
                  <Loader.Item height="188px" />
                </Loader>
              </li>
            ))}
        </ul>
      )}
    </Window>
  );
});

type CardProps = { title: string; text: string; isBusy: boolean; choose: () => void; children: ReactNode };

function Card({ title, text, isBusy, choose, children }: CardProps) {
  return (
    <button
      type="button"
      data-example
      aria-busy={isBusy}
      onClick={choose}
      className={cn(
        "flex size-full flex-col overflow-hidden rounded-lg border border-subtle bg-surface-1 text-start hover:border-accent-strong focus-visible:outline-2 focus-visible:outline-accent-strong",
        isBusy && "border-accent-strong motion-safe:animate-pulse"
      )}
    >
      <span className="grid h-26 w-full shrink-0 place-items-center overflow-hidden border-b border-subtle bg-canvas">
        {children}
      </span>
      <span className="flex flex-col gap-0.5 p-3">
        <span className="text-body-sm-medium text-primary">{title}</span>
        <span className="text-caption-md-regular text-secondary">{text}</span>
      </span>
    </button>
  );
}
