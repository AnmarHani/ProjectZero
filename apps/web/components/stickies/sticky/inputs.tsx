/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { Controller, useForm } from "react-hook-form";
// plane imports
import type { EditorRefApi } from "@plane/editor";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W35)
import type { TSticky } from "@plane/types";
import { cn, isCommentEmpty } from "@plane/utils";
import { StickyEditor } from "@/components/editor/sticky-editor";
// hooks
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useCursor, useStickyText } from "@/projectzero/stickies/use-sticky-text"; // PROJECTZERO-PATCH(W35)

// const StickyEditor = dynamic(() => import("../../editor/sticky-editor").then((mod) => mod.StickyEditor), {
//   ssr: false,
// });

type TProps = {
  stickyData: Partial<TSticky> | undefined;
  workspaceSlug: string;
  handleUpdate: (payload: Partial<TSticky>) => void;
  stickyId: string | undefined;
  showToolbar?: boolean;
  handleChange: (data: Partial<TSticky>) => Promise<void>;
  handleDelete: () => void;
  // PROJECTZERO-PATCH(W35) begin
  isFloating?: boolean;
  pinButton?: React.ReactNode;
  // PROJECTZERO-PATCH(W35) end
};

export function StickyInput(props: TProps) {
  const { stickyData, workspaceSlug, handleUpdate, stickyId, handleDelete, handleChange, showToolbar } = props;
  const { isFloating, pinButton } = props; // PROJECTZERO-PATCH(W35)
  // refs
  const editorRef = useRef<EditorRefApi>(null);
  // PROJECTZERO-PATCH(W35) begin
  const keepText = useStickyText(editorRef, stickyId);
  const hasCursor = useCursor(editorRef, stickyId);
  const { t } = useTranslation();
  // PROJECTZERO-PATCH(W35) end
  // navigation
  const pathname = usePathname();
  // store hooks
  const { getWorkspaceBySlug } = useWorkspace();
  // derived values
  const workspaceId = getWorkspaceBySlug(workspaceSlug)?.id?.toString() ?? "";
  const isStickiesPage = pathname?.includes("stickies");
  // form info
  const { handleSubmit, reset, control } = useForm<TSticky>({
    defaultValues: {
      description_html: stickyData?.description_html,
    },
  });
  // handle description update
  const handleFormSubmit = useCallback(
    async (formdata: Partial<TSticky>) => {
      await handleUpdate({
        description_html: formdata.description_html ?? "<p></p>",
      });
    },
    [handleUpdate]
  );
  // reset form values
  useEffect(() => {
    if (!stickyId) return;
    reset({
      id: stickyId,
      description_html: stickyData?.description_html?.trim() === "" ? "<p></p>" : stickyData?.description_html,
    });
  }, [stickyData, stickyId, reset]);

  return (
    <div className={cn("flex-1", isFloating && "h-full") /* PROJECTZERO-PATCH(W35) */}>
      <Controller
        name="description_html"
        control={control}
        render={({ field: { onChange } }) => (
          <StickyEditor
            id={`description-${stickyId}`}
            initialValue={stickyData?.description_html ?? ""}
            value={null}
            autofocus={hasCursor} // PROJECTZERO-PATCH(W35)
            workspaceSlug={workspaceSlug}
            workspaceId={workspaceId}
            onChange={(_description, description_html) => {
              keepText(description_html); // PROJECTZERO-PATCH(W35)
              onChange(description_html);
              handleSubmit(handleFormSubmit)();
            }}
            placeholder={(_, value) => {
              const isContentEmpty = isCommentEmpty(value);
              if (!isContentEmpty) return "";
              return t("stickies.placeholder"); // PROJECTZERO-PATCH(W35)
            }}
            containerClassName={cn(
              "vertical-scrollbar scrollbar-sm max-h-[540px] min-h-[256px] w-full overflow-y-scroll p-4 text-body-sm-regular",
              {
                "max-h-[588px]": isStickiesPage,
              },
              isFloating && "max-h-none min-h-0 flex-1 overflow-y-auto pt-0 pb-2" // PROJECTZERO-PATCH(W35)
            )}
            uploadFile={async () => ""}
            duplicateFile={async () => ""}
            showToolbar={showToolbar}
            // PROJECTZERO-PATCH(W35) begin
            parentClassName={cn("border-none p-0", isFloating && "flex h-full flex-col")}
            showToolbarInitially={!isFloating}
            pinButton={pinButton}
            // PROJECTZERO-PATCH(W35) end
            handleDelete={handleDelete}
            handleColorChange={handleChange}
            ref={editorRef}
          />
        )}
      />
    </div>
  );
}
