// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { peopleService } from "@/projectzero/services/people.service";
import type { TImportPreview, TNewInvitation } from "@/projectzero/services/people.service";

const EXAMPLE =
  "email,manager_email,teams,departments,locale\nsara@example.org,omar@example.org,Budget approvers,IT;HR,en\n";

type Props = {
  slug: string;
  onInvited: (made: TNewInvitation[]) => Promise<void>;
  onClose: () => void;
};

/** Invites the people of a CSV file. The server checks it first, and takes it whole or not at all. */
export function ImportDialog({ slug, onInvited, onClose }: Props) {
  const { t } = useTranslation();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<TImportPreview | null>(null);
  const [error, setError] = useState("");
  const [isBusy, setIsBusy] = useState(false);

  const run = async (work: () => Promise<void>) => {
    setIsBusy(true);
    setError("");
    try {
      await work();
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-common:try_again"));
    }
    setIsBusy(false);
  };

  const check = (chosen: File) => {
    setFile(chosen);
    setPreview(null);
    void run(async () => setPreview(await peopleService.previewImport(slug, chosen)));
  };

  const isReady = !!file && !!preview && preview.problems.length === 0;

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="lg">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-people:import.title")}</DialogTitle>
              <DialogDescription>{t("pz-people:import.about")}</DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4 pb-2">
              <div className="flex flex-wrap items-center gap-3">
                <input
                  ref={input}
                  type="file"
                  accept=".csv,text/csv"
                  className="hidden"
                  onChange={(event) => {
                    const chosen = event.target.files?.[0];
                    if (chosen) check(chosen);
                    // The same file can be chosen again after a correction.
                    event.target.value = "";
                  }}
                />
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  label={t(file ? "pz-people:import.another" : "pz-people:import.choose")}
                  loading={isBusy && !preview}
                  disabled={isBusy}
                  onClick={() => input.current?.click()}
                />
                {file ? (
                  <bdi className="text-body-xs-regular text-secondary">{file.name}</bdi>
                ) : (
                  <a
                    href={`data:text/csv;charset=utf-8,${encodeURIComponent(EXAMPLE)}`}
                    download="people.csv"
                    className="text-body-xs-medium text-link-primary hover:underline"
                  >
                    {t("pz-people:import.example")}
                  </a>
                )}
              </div>
              {error && <Banner variant="danger" placement="inline" title={error} />}
              {preview && preview.problems.length > 0 && (
                <Banner
                  variant="danger"
                  placement="inline"
                  title={t("pz-people:import.problems", { count: preview.problems.length })}
                  description={
                    <ul className="flex max-h-48 flex-col gap-1 overflow-y-auto">
                      {preview.problems.map(({ row, column, value, message }) => (
                        <li key={`${row} ${column} ${value} ${message}`}>{message}</li>
                      ))}
                    </ul>
                  }
                />
              )}
              {preview && (
                <div className="flex max-h-72 min-h-0 flex-col">
                  <DataTable
                    columns={[
                      { key: "email", content: t("pz-people:email"), tdRender: ({ email }) => <bdi>{email}</bdi> },
                      {
                        key: "manager",
                        content: t("pz-people:manager"),
                        tdRender: ({ manager }) => <bdi>{manager?.display_name}</bdi>,
                      },
                      {
                        key: "joins",
                        content: t("pz-people:invite.joins"),
                        tdRender: ({ departments, teams }) => (
                          <bdi>{[...departments, ...teams].map(({ label }) => label).join(", ")}</bdi>
                        ),
                      },
                    ]}
                    data={preview.rows}
                    keyExtractor={({ row }) => String(row)}
                  />
                </div>
              )}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-people:invite.send", { count: Math.max(preview?.rows.length ?? 0, 1) })}
            loading={isBusy && !!preview}
            disabled={!isReady}
            onClick={() => file && void run(async () => onInvited(await peopleService.import(slug, file)))}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
