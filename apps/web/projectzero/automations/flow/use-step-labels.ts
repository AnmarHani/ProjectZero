// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import { useWords } from "../use-words";
import { inOrder, linesFrom, portsOf, stepOf } from "./graph";
import { detailOf, useSpeaker } from "./say";
import { caseName, plain, sentence, titleOf } from "./sentence";
import { useFlowStore } from "./store";

/** Each step in words, with its place in the order, how it stands and where it leads. */
export function useStepLabels() {
  const { t } = useWords();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const { shown: graph, kinds, run, turns } = store;
  const { problems: found } = store.flow;
  // The canvas draws again when one of them is another object.
  return useMemo(() => labelsOf(), [graph, kinds, run, turns, found, speaker, t]); // oxlint-disable-line react/exhaustive-deps

  function labelsOf() {
    const steps = inOrder(graph, kinds);
    const says = (id: string) => {
      const step = stepOf(graph, id)!;
      return titleOf(step, speaker);
    };
    return new Map(
      steps.map((step, i) => {
        const kind = kinds.get(step.kind);
        const ports = portsOf(step, kind, {
          error: t("pz-flow:port.error"),
          empty: t("pz-flow:port.empty"),
          case: (is) => caseName(is, step, t),
        });
        const leads = ports.flatMap(({ key, label }) =>
          linesFrom(graph, step.id, key).map(({ to }) =>
            ports.length > 1
              ? t("pz-flow:said.leads", { port: label, step: says(to) })
              : t("pz-flow:said.next", { step: says(to) })
          )
        );
        const last = store.runsOf(step.id).at(-1);
        const problems = store.problemsOf(step.id).length;
        const parts = [
          t("pz-flow:said.position", { n: i + 1, all: steps.length }),
          step.name,
          plain(sentence(step, kind, speaker)),
          detailOf(step, kind, speaker),
          step.off ? t("pz-flow:step.is_off") : "",
          last ? t(`pz-flow:outcome.${last.status}`) : store.run ? t("pz-flow:outcome.not_reached") : "",
          problems ? t("pz-flow:problems.count", { n: problems }) : "",
          ...leads,
        ];
        return [step.id, parts.filter(Boolean).join(". ")];
      })
    );
  }
}
