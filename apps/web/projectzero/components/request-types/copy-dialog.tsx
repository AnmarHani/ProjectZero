// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import { SearchSelect } from "@/projectzero/components/search-select";
import { typeSpots } from "@/projectzero/places/tree";
import { useReloadTree, useTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestTypeService } from "@/projectzero/services/request-type.service";
import type { TRequestType, TTypeSummary } from "./types";

type Props = {
  type: TTypeSummary;
  onClose: () => void;
  onCopied: (type: TRequestType) => void;
};

const idOf = ({ department, folder }: ReturnType<typeof typeSpots>[number]) => folder?.id ?? department?.id ?? "";

/** A new draft from another type, in any place where the person builds types. */
export function CopyTypeDialog({ type, onClose, onCopied }: Props) {
  const { t } = useTranslation();
  const { tree } = useTree();
  const reloadTree = useReloadTree();
  const [names, setNames] = useState({
    en: type.name.en && `${type.name.en} ${t("pz-request-types:copy.suffix_en")}`,
    ar: type.name.ar && `${type.name.ar} ${t("pz-request-types:copy.suffix_ar")}`,
  });
  const [place, setPlace] = useState(type.department_id);
  const [nameError, setNameError] = useState<string>();
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);
  const spots = tree ? typeSpots(tree) : [];

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const name = trimNames(names);
    if (!name.en && !name.ar) {
      setNameError(t("pz-common:name.needed"));
      return;
    }
    const spot = spots.find((one) => idOf(one) === place);
    setIsSaving(true);
    try {
      const made = await requestTypeService.copy(type.id, {
        name,
        department: spot?.department?.id ?? type.department_id,
        folder: spot?.folder?.id ?? null,
      });
      void reloadTree();
      onCopied(made);
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-common:try_again"));
      setIsSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <form onSubmit={(event) => void submit(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-request-types:copy.title", { name: type.name.label })}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <p className="text-body-xs-regular text-secondary">{t("pz-request-types:copy.text")}</p>
                <NameFields
                  value={names}
                  onChange={(value) => {
                    setNames(value);
                    setNameError(undefined);
                  }}
                  error={nameError}
                />
                <SearchSelect
                  label={t("pz-request-types:copy.place")}
                  placeholder={t("pz-request-types:copy.place")}
                  options={spots.map((spot) => ({
                    value: idOf(spot),
                    label: [spot.department?.label, spot.folder?.label].filter(Boolean).join(" / "),
                  }))}
                  value={place}
                  onChange={setPlace}
                />
                {error && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {error}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("common.cancel")} />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={isSaving}
              label={t("pz-request-types:copy.action")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
