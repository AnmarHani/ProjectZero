// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { MutableRefObject, ReactNode } from "react";
import useSWR from "swr";
import { DialogActions, DialogBody, DialogMain } from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TRun, TTarget, TUse } from "@/projectzero/services/template.service";
import { ReadNotice, UseTemplatePanel } from "../use-dialog";

type Props = {
  templateId: string;
  target: TTarget | null;
  onDone: (run: TRun) => void;
  onClose: () => void;
  renderTopFields?: () => ReactNode;
  renderMany?: (body: TUse) => ReactNode;
  discard?: (isChanged: boolean) => ReactNode;
  submitRef?: MutableRefObject<() => void>;
  onBusy?: (busy: boolean) => void;
};

/** Embedded in a New window that owns the target and can supply its own submit and discard controls. */
export function ProjectZeroUseTemplate({ templateId, target, onDone, ...props }: Props) {
  const { currentLocale } = useTranslation();
  const { data: me } = useUser();
  const { data, error, mutate } = useSWR(["pz-template", templateId, me?.id, currentLocale], () =>
    templateService.read(templateId)
  );
  const isProject = target && "project" in target;
  if (!error && data?.can.use && !data.hidden && data.version && data.payload)
    return (
      <UseTemplatePanel
        key={templateId}
        template={data}
        payload={data.payload}
        projectId={isProject ? target.project : null}
        startPlace={target && !isProject ? target : undefined}
        onUsed={onDone}
        {...props}
      />
    );
  return (
    <>
      <DialogMain>
        <DialogBody>
          <ReadNotice isRead={!!data && !error} error={error as TPzError | undefined} onRetry={() => void mutate()} />
        </DialogBody>
      </DialogMain>
      <DialogActions>{props.discard?.(false)}</DialogActions>
    </>
  );
}
