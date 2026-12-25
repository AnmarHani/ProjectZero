// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useRef, useState } from "react";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { StarFilled, StarOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import { displayValue } from "@/projectzero/fields/format";
import { STARS } from "@/projectzero/fields/inputs/rating";
import { isolated } from "@/projectzero/i18n/label";
import { requestService } from "@/projectzero/services/request.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useRefreshRequests } from "../detail/use-request";
import type { TRequestDetail } from "../types";
import { ratingCacheKey, ratingMode } from "./rating";

export function RequestRating({ request }: { request: TRequestDetail }) {
  const { id, pz } = request;
  const { rating, number } = pz;
  const mode = ratingMode(pz);
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const refresh = useRefreshRequests();
  const { mutate } = useSWRConfig();
  const fieldId = useId();
  const section = useRef<HTMLDivElement>(null);
  const [editing, setEditing] = useState(false);
  const [score, setScore] = useState<number | null>(null);
  const [comment, setComment] = useState("");
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  if (mode === "hidden") return null;
  const editingScore = mode === "new" || (mode === "change" && editing);
  const focus = () => requestAnimationFrame(() => section.current?.focus({ preventScroll: true }));
  const change = () => {
    setScore(rating?.score ?? null);
    setComment(rating?.comment ?? "");
    setFailure("");
    setEditing(true);
    requestAnimationFrame(() => section.current?.querySelector<HTMLInputElement>("input:checked")?.focus());
  };
  const send = async () => {
    if (!score || !editingScore || sending.current) return;
    sending.current = true;
    setBusy(true);
    setFailure("");
    try {
      const updated = await requestService.rate(id, score, comment.trim());
      // Both the panel and the page may hold a copy. Keep this response private to the current account.
      await mutate((key) => ratingCacheKey(key, user?.id, id, number), updated, { revalidate: false });
      setEditing(false);
      setToast({ type: "success", title: t("pz-requests:rating.saved") });
      focus();
    } catch (problem) {
      const { code, message } = problem as TPzError;
      const text = message || t("pz-common:try_again");
      if (["forbidden", "not_found", "not_resolved", "rating_closed"].includes(code)) {
        setEditing(false);
        setToast({ type: "error", title: t("pz-requests:not_done"), message: text });
        await refresh();
      } else setFailure(text);
    } finally {
      sending.current = false;
      setBusy(false);
    }
  };
  const until =
    rating &&
    mode === "change" &&
    displayValue(
      { type: "datetime", config: {}, options: [] },
      rating.editable_until,
      currentLocale,
      user?.user_timezone ?? "UTC"
    );
  const ask = t("pz-requests:rating.ask");
  return (
    <div ref={section} tabIndex={-1} className="flex min-w-0 flex-col gap-2 text-body-xs-regular outline-none">
      {editingScore ? (
        <>
          <div className="flex flex-wrap items-end justify-between gap-2 px-1 [&_label:has(input[type=radio])]:p-2">
            <FieldInput
              question={{
                type: "rating",
                field_id: fieldId,
                required: false,
                label: { en: ask, ar: ask },
                help: { en: "", ar: "" },
                options: [],
              }}
              value={score}
              onChange={(value) => {
                setScore(typeof value === "number" ? value : null);
                setFailure("");
              }}
              disabled={busy}
            />
          </div>
          {(score || editing || comment) && (
            <>
              <TextAreaField
                size="lg"
                id={fieldId}
                rows={2}
                maxLength={1000}
                dir={comment ? "auto" : undefined}
                value={comment}
                disabled={busy}
                label={t("pz-requests:rating.comment")}
                onChange={(event) => {
                  setComment(event.target.value);
                  setFailure("");
                }}
              />
              {failure && (
                <p role="alert" className="text-danger-primary">
                  {failure}
                </p>
              )}
              <div className="flex flex-wrap justify-end gap-2">
                {editing && (
                  <Button
                    variant="secondary"
                    size="md"
                    stretch="auto"
                    label={t("cancel")}
                    disabled={busy}
                    onClick={() => {
                      setEditing(false);
                      focus();
                    }}
                  />
                )}
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  label={t(editing ? "pz-requests:rating.save" : "pz-requests:rating.send")}
                  disabled={busy || !score}
                  loading={busy}
                  onClick={() => void send()}
                />
              </div>
            </>
          )}
        </>
      ) : (
        rating && (
          <>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <strong className="text-body-xs-semibold text-primary">{t("pz-requests:rating.title")}</strong>
              <span
                role="img"
                aria-label={t("pz-fields:rating", { value: rating.score })}
                className="flex items-center gap-1 text-primary"
              >
                {STARS.map((star) => (
                  <Icon key={star} icon={star <= rating.score ? StarFilled : StarOutline} />
                ))}
              </span>
              {mode === "change" && (
                <Button
                  size="sm"
                  variant="secondary"
                  stretch="auto"
                  label={t("pz-requests:rating.change")}
                  onClick={change}
                />
              )}
            </div>
            {rating.comment && (
              <p dir="auto" className="break-words whitespace-pre-wrap text-primary">
                {rating.comment}
              </p>
            )}
            {until && <p>{t("pz-requests:rating.until", { date: isolated(until) })}</p>}
          </>
        )
      )}
    </div>
  );
}
