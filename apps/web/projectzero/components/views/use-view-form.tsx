/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { IProjectView } from "@plane/types";
import { storedNames } from "../../i18n/state-name";
import { nodeOf } from "../../places/tree";
import { useTree } from "../../places/use-tree";
import { useAccess } from "../../store/use-access";
import type { TPzError } from "../../services/pz-api.service";
import { NameFields, trimNames } from "../name-fields";
import { fromView, toPayload } from "./sharing";
import { ProjectZeroViewSharing } from "./view-sharing";

type TFields = Pick<IProjectView, "name" | "name_ar" | "pz">;
type TView = TFields & Pick<IProjectView, "access">;

export function useViewForm(view?: TView | null, initial?: Partial<TFields> | null, projectId?: string) {
  const { t } = useTranslation();
  const { tree } = useTree();
  const { can } = useAccess();
  const [names, setNames] = useState(() =>
    view ? storedNames(view) : { en: initial?.name ?? "", ar: initial?.name_ar ?? "" }
  );
  const [sharing, setSharing] = useState(() => fromView(view));
  const [nameError, setNameError] = useState<string>();
  const [audienceError, setAudienceError] = useState<string>();
  const readOnly = view?.pz?.can_change === false;
  const permitted =
    view?.pz && "can_publish" in view.pz
      ? view.pz.can_publish === true
      : !projectId || can("project.views.manage", { project: projectId });
  const place = !projectId ? "workspace" : tree && nodeOf(tree, projectId)?.kind === "list" ? "list" : "project";

  const save = async (submit: (fields: TFields) => Promise<void>) => {
    if (readOnly) return;
    const { en, ar } = trimNames(names);
    const payload = toPayload(sharing, view);
    setNameError(en || ar ? undefined : t("pz-common:name.needed"));
    setAudienceError(payload ? undefined : t("pz-views:empty"));
    if (!(en || ar) || !payload) return;
    try {
      await submit({ name: en, name_ar: ar, ...payload });
    } catch (error) {
      if ((error as TPzError | undefined)?.code === "invalid_audience") {
        setAudienceError(t("pz-views:invalid"));
        return;
      }
      setToast({ type: "error", title: t("pz-views:failed") });
    }
  };

  const changeNames = (next: typeof names) => {
    setNames(next);
    setNameError(undefined);
  };
  const nameField =
    sharing.sharing === "private" && !names.ar ? (
      <InputField
        size="lg"
        orientation="vertical"
        type="text"
        maxLength={255}
        dir="auto"
        name="name"
        aria-label={t("common.title")}
        placeholder={t("common.title")}
        value={names.en}
        onChange={(event) => changeNames({ ...names, en: event.target.value })}
        error={nameError}
      />
    ) : (
      <div className="grid gap-2 sm:grid-cols-2">
        <NameFields value={names} onChange={changeNames} error={nameError} />
      </div>
    );
  const sharingField =
    !permitted && !readOnly && view?.pz?.is_mine !== false ? (
      <p className="text-body-xs-regular text-secondary">{t("pz-views:permission")}</p>
    ) : (
      <ProjectZeroViewSharing
        value={sharing}
        onChange={(next) => {
          setSharing(next);
          setAudienceError(undefined);
        }}
        place={place}
        readOnly={readOnly || view?.pz?.is_mine === false}
        error={audienceError}
      />
    );
  return { nameField, sharingField, readOnly, save };
}
