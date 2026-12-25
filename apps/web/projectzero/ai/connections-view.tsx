// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { format } from "date-fns";
import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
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
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { whatItMeans } from "./test-meaning";
import { aiSettingsService } from "@/projectzero/services/ai-settings.service";
import type { TAiConnection, TAiConnectionUsage, TAiReport } from "@/projectzero/services/ai-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ConnectionDialog } from "./connection-dialog";

type TTestProgress = { id: string; seconds: number; position: number; hasAnswered: boolean };

type Props = {
  connections: TAiConnection[] | undefined;
  error: unknown;
  onRetry: () => void;
  onChanged: () => Promise<void>;
};

/** The saved AI connections. */
export function ConnectionsView({ connections, error, onRetry, onChanged }: Props) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<TAiConnection | null | "new">(null);
  const [deleting, setDeleting] = useState<TAiConnection | null>(null);
  const [testing, setTesting] = useState<TTestProgress | null>(null);
  const [testError, setTestError] = useState<{ id: string; message: string } | null>(null);
  const abortRef = useRef<AbortController>(undefined);

  useEffect(() => () => abortRef.current?.abort(), []);

  const isTesting = !!testing;
  useEffect(() => {
    if (!isTesting) return;
    const timer = setInterval(() => setTesting((now) => now && { ...now, seconds: now.seconds + 1 }), 1000);
    return () => clearInterval(timer);
  }, [isTesting]);

  const runTest = async (conn: TAiConnection) => {
    abortRef.current?.abort();
    const { signal } = (abortRef.current = new AbortController());
    setTestError(null);
    setTesting({ id: conn.id, seconds: 0, position: 0, hasAnswered: false });
    try {
      let report: TAiReport | null = null;
      for await (const { name, data } of aiSettingsService.testConnection(conn.id, signal)) {
        if (name === "waiting") setTesting((now) => now && { ...now, position: data.position });
        else if (name === "first_word") setTesting((now) => now && { ...now, hasAnswered: true });
        else report = data;
      }
      if (report) await onChanged();
    } catch (err) {
      if (!signal.aborted) {
        setTestError({ id: conn.id, message: (err as Partial<TPzError>).message || t("pz-settings:try_again") });
      }
    } finally {
      setTesting(null);
    }
  };

  if (error) {
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-ai-settings:could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: onRetry, variant: "secondary" }]}
      />
    );
  }

  if (!connections) {
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="56px" width="100%" />
        <Loader.Item height="104px" width="100%" />
        <Loader.Item height="104px" width="100%" />
      </Loader>
    );
  }

  return (
    <section className="flex flex-col gap-5">
      <SettingsHeading
        variant="h6"
        title={t("pz-ai-settings:connections.title")}
        description={t("pz-ai-settings:connections.about")}
        control={
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-ai-settings:connections.add")}
            onClick={() => setEditing("new")}
          />
        }
      />

      {connections.length === 0 ? (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-ai-settings:connections.empty_title")}
          description={t("pz-ai-settings:connections.empty_about")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[
            {
              label: t("pz-ai-settings:connections.add"),
              onClick: () => setEditing("new"),
              variant: "primary",
            },
          ]}
        />
      ) : (
        <div className="flex flex-col gap-3">
          {connections.map((conn) => {
            const isRowTesting = testing?.id === conn.id;
            const statusVariant =
              conn.last_test_ok === true ? "success" : conn.last_test_ok === false ? "danger" : "neutral";
            const statusLabel =
              conn.last_test_ok === true
                ? t("pz-ai-settings:status.working")
                : conn.last_test_ok === false
                  ? t("pz-ai-settings:status.failed")
                  : t("pz-ai-settings:status.untested");
            const progressText =
              isRowTesting && testing
                ? testing.position > 1
                  ? t("pz-ai:ahead", { count: testing.position - 1 })
                  : t(testing.hasAnswered ? "pz-ai-settings:test.writing" : "pz-ai-settings:test.waiting", {
                      seconds: testing.seconds,
                    })
                : "";
            const rowError = testError?.id === conn.id ? testError.message : "";

            return (
              <article key={conn.id} className="flex flex-col gap-3 rounded-lg border border-subtle bg-surface-1 p-4">
                <div className="flex flex-col gap-3 @min-[36rem]:flex-row @min-[36rem]:items-start @min-[36rem]:justify-between">
                  <div className="flex min-w-0 flex-1 flex-col gap-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-body-sm-semibold text-primary">{conn.name}</h3>
                      <Badge variant="neutral" size="sm" label={t(`pz-ai-settings:providers.${conn.provider}`)} />
                      <Badge variant={statusVariant} size="sm" label={statusLabel} />
                      {conn.is_external && (
                        <Badge variant="warning" size="sm" label={t("pz-ai-settings:public.badge")} />
                      )}
                    </div>
                    <div className="flex flex-col gap-0.5 text-caption-md-regular text-secondary @min-[36rem]:flex-row @min-[36rem]:flex-wrap @min-[36rem]:items-center @min-[36rem]:gap-x-3 @min-[36rem]:gap-y-1">
                      <bdi dir="ltr" className="font-mono max-w-full truncate text-caption-sm-regular">
                        {conn.base_url}
                      </bdi>
                      <span className="hidden text-tertiary @min-[36rem]:inline" aria-hidden="true">
                        ·
                      </span>
                      <bdi dir="ltr" className="font-medium break-all text-primary">
                        {conn.model}
                      </bdi>
                      <span className="hidden text-tertiary @min-[36rem]:inline" aria-hidden="true">
                        ·
                      </span>
                      <span>
                        {t(conn.key_set ? "pz-ai-settings:connections.key_set" : "pz-ai-settings:connections.no_key")}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      stretch="auto"
                      label={t(isRowTesting ? "pz-ai:stop" : "pz-ai-settings:test.short")}
                      onClick={() => (isRowTesting ? abortRef.current?.abort() : void runTest(conn))}
                      disabled={isTesting && !isRowTesting}
                    />
                    <Button
                      variant="secondary"
                      size="sm"
                      stretch="auto"
                      label={t("pz-ai-settings:connections.edit")}
                      onClick={() => setEditing(conn)}
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      stretch="auto"
                      label={t("pz-ai-settings:connections.delete")}
                      onClick={() => setDeleting(conn)}
                    />
                  </div>
                </div>

                {conn.is_external && (
                  <p className="text-caption-sm-regular text-warning-primary">{t("pz-ai-settings:public.title")}</p>
                )}

                <div className="flex flex-wrap items-center gap-2 text-caption-sm-regular text-tertiary">
                  <span>{t("pz-ai-settings:connections.assigned_to")}:</span>
                  {conn.assigned_capabilities.length > 0 ? (
                    conn.assigned_capabilities.map((cap) => (
                      <Badge key={cap} variant="neutral" size="sm" label={t(`pz-ai-settings:types.${cap}.title`)} />
                    ))
                  ) : (
                    <span>{t("pz-ai-settings:connections.not_assigned")}</span>
                  )}
                  {conn.last_test_at && !isRowTesting && (
                    <span className="ms-auto">
                      {t("pz-ai-settings:test.at", { time: format(new Date(conn.last_test_at), "PP p") })}
                    </span>
                  )}
                </div>

                {isRowTesting && (
                  <p role="status" className="text-caption-md-regular text-secondary">
                    {progressText}
                  </p>
                )}
                {rowError && <Banner variant="danger" placement="inline" title={rowError} />}
                {!isRowTesting && !rowError && conn.last_test_ok === false && conn.last_test_message && (
                  <Banner variant="danger" placement="inline" title={conn.last_test_message} />
                )}
                {!isRowTesting && !rowError && conn.last_test_ok && conn.last_test_report && (
                  <div className="flex flex-col gap-1 text-caption-md-regular text-secondary" role="status">
                    {conn.last_test_report.first_word_seconds != null &&
                      conn.last_test_report.words_per_second != null && (
                        <p>
                          {t("pz-ai-settings:test.speed", {
                            first: conn.last_test_report.first_word_seconds,
                            speed: conn.last_test_report.words_per_second,
                          })}
                        </p>
                      )}
                    {whatItMeans(conn.last_test_report, t).map((sentence) => (
                      <p key={sentence}>{sentence}</p>
                    ))}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}

      {editing !== null && (
        <ConnectionDialog
          connection={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            void onChanged();
          }}
        />
      )}

      {deleting && (
        <DeleteConnectionDialog
          connection={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={() => {
            setDeleting(null);
            void onChanged();
          }}
        />
      )}
    </section>
  );
}

function DeleteConnectionDialog({
  connection,
  onClose,
  onDeleted,
}: {
  connection: TAiConnection;
  onClose: () => void;
  onDeleted: () => void;
}) {
  const { t } = useTranslation();
  const [usage, setUsage] = useState<TAiConnectionUsage | null>(null);
  const [loadError, setLoadError] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const found = await aiSettingsService.connectionUsage(connection.id);
        if (active) setUsage(found);
      } catch (err) {
        if (active) setLoadError((err as Partial<TPzError>).message || t("pz-settings:try_again"));
      }
    })();
    return () => {
      active = false;
    };
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- load once per opened connection
  }, [connection.id]);

  const confirmDelete = async () => {
    setIsDeleting(true);
    try {
      await aiSettingsService.deleteConnection(connection.id, !!usage?.in_use);
      onDeleted();
    } catch (err) {
      const { code, message, details } = err as TPzError;
      if (code === "connection_in_use") {
        setUsage({
          capabilities: (details.capabilities as TAiConnectionUsage["capabilities"]) ?? [],
          in_use: true,
        });
      } else {
        setToast({ type: "error", title: t("pz-settings:not_saved"), message: message || t("pz-settings:try_again") });
      }
      setIsDeleting(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !isDeleting && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-ai-settings:delete.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-3 pb-2">
              <p className="text-body-sm-regular text-secondary">
                {t("pz-ai-settings:delete.body", { name: connection.name })}
              </p>
              {loadError && <Banner variant="danger" placement="inline" title={loadError} />}
              {!usage && !loadError && (
                <p className="text-caption-md-regular text-tertiary">{t("pz-ai-settings:delete.loading")}</p>
              )}
              {usage?.in_use && (
                <Banner variant="warning" placement="inline" title={t("pz-ai-settings:delete.in_use_warning")} />
              )}
              {usage && usage.capabilities.length > 0 && (
                <div className="flex flex-col gap-1.5">
                  <span className="text-caption-md-medium text-secondary">
                    {t("pz-ai-settings:delete.capabilities_heading")}
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {usage.capabilities.map((cap) => (
                      <Badge key={cap} variant="warning" size="sm" label={t(`pz-ai-settings:types.${cap}.title`)} />
                    ))}
                  </div>
                </div>
              )}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("cancel")}
            disabled={isDeleting}
            onClick={onClose}
          />
          <Button
            variant="danger"
            size="md"
            stretch="auto"
            label={t("pz-ai-settings:delete.confirm")}
            loading={isDeleting}
            disabled={!usage && !loadError}
            onClick={() => void confirmDelete()}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
