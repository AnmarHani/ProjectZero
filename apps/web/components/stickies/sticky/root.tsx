/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useState } from "react";
import { debounce } from "lodash-es";
import { observer } from "mobx-react";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
// plane types
import type { TSticky } from "@plane/types";
// plane utils
import { cn } from "@plane/utils";
// hooks
import { useSticky } from "@/hooks/use-stickies";
import { PinnedMark, StickyPinButton } from "@/projectzero/stickies/list-parts"; // PROJECTZERO-PATCH(W35)
// components
import { STICKY_COLORS_LIST } from "../../editor/sticky-editor/color-palette";
import { StickyDeleteModal } from "../delete-modal";
import { StickyInput } from "./inputs";
import { getRandomStickyColor, useStickyOperations } from "./use-operations";

type TProps = {
  onClose?: () => void;
  workspaceSlug: string;
  className?: string;
  stickyId: string | undefined;
  showToolbar?: boolean;
  handleLayout?: () => void;
  isFloating?: boolean; // PROJECTZERO-PATCH(W35)
};
export const StickyNote = observer(function StickyNote(props: TProps) {
  const { onClose, workspaceSlug, className = "", stickyId, showToolbar, handleLayout } = props;
  const { isFloating } = props; // PROJECTZERO-PATCH(W35)
  // navigation
  // const pathName = usePathname();
  // states
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  // store hooks
  const { stickies } = useSticky();
  // plane hooks
  const { t } = useTranslation();
  // sticky operations
  const { stickyOperations } = useStickyOperations({ workspaceSlug });
  // derived values
  const stickyData: Partial<TSticky> = stickyId ? stickies[stickyId] : { background_color: getRandomStickyColor() };
  // const isStickiesPage = pathName?.includes("stickies");
  const backgroundColor =
    STICKY_COLORS_LIST.find((c) => c.key === stickyData?.background_color)?.backgroundColor ||
    STICKY_COLORS_LIST[0].backgroundColor;

  const handleChange = useCallback(
    async (payload: Partial<TSticky>) => {
      if (stickyId) {
        await stickyOperations.update(stickyId, payload);
      } else {
        await stickyOperations.create({
          ...stickyData,
          ...payload,
        });
      }
    },
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    [stickyId, stickyOperations]
  );

  // oxlint-disable-next-line react-hooks/exhaustive-deps
  const debouncedFormSave = useCallback(
    debounce(async (payload: Partial<TSticky>) => {
      await handleChange(payload);
    }, 500),
    [stickyOperations, stickyData, handleChange]
  );

  const handleDelete = async () => {
    if (!stickyId) return;
    onClose?.();
    stickyOperations.remove(stickyId);
  };

  return (
    <>
      <StickyDeleteModal
        isOpen={isDeleteModalOpen}
        handleSubmit={handleDelete}
        handleClose={() => setIsDeleteModalOpen(false)}
      />
      <div
        className={cn(
          "group/sticky flex h-fit w-full flex-col overflow-y-scroll rounded-lg",
          isFloating && "h-full overflow-hidden", // PROJECTZERO-PATCH(W35)
          className
        )}
        data-sticky // PROJECTZERO-PATCH(W35)
        style={{
          backgroundColor,
        }}
      >
        {/* {isStickiesPage && <StickyItemDragHandle isDragging={false} />}{" "} */}
        {onClose && (
          <button type="button" className="flex shrink-0 justify-end p-2.5" onClick={onClose} aria-label={t("close")}>
            <CloseOutline className="size-4" />
          </button>
        )}
        {stickyId && !isFloating && <PinnedMark id={stickyId} />} {/* PROJECTZERO-PATCH(W35) */}
        {/* inputs */}
        {/* PROJECTZERO-PATCH(W35) */}
        <div className={cn({ "-mt-2": !!onClose, "h-full": isFloating })}>
          <StickyInput
            stickyData={stickyData}
            workspaceSlug={workspaceSlug}
            handleUpdate={(payload) => {
              handleLayout?.();
              debouncedFormSave(payload);
            }}
            stickyId={stickyId}
            handleDelete={() => setIsDeleteModalOpen(true)}
            handleChange={handleChange}
            showToolbar={showToolbar}
            // PROJECTZERO-PATCH(W35) begin
            isFloating={isFloating}
            pinButton={stickyId && !isFloating ? <StickyPinButton id={stickyId} /> : null}
            // PROJECTZERO-PATCH(W35) end
          />
        </div>
      </div>
    </>
  );
});
