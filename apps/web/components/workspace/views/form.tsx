/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Controller, useForm } from "react-hook-form";
// plane imports
import { ReaderControls } from "@/projectzero/components/views/view-controls"; // PROJECTZERO-PATCH(W42)
import { LayoutDropDown } from "@/components/dropdowns/layout"; // PROJECTZERO-PATCH(W42)
import { LimitedViewNotice } from "@/projectzero/components/views/limited-view-notice"; // PROJECTZERO-PATCH(W24)
import { settingsPayload } from "@/projectzero/components/views/sharing"; // PROJECTZERO-PATCH(W24)
import { useViewForm } from "@/projectzero/components/views/use-view-form"; // PROJECTZERO-PATCH(W24)
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { ISSUE_DISPLAY_FILTERS_BY_PAGE } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
import type { IIssueDisplayFilterOptions, IIssueDisplayProperties, IWorkspaceView, IIssueFilters } from "@plane/types";
import { EIssueLayoutTypes, EIssuesStoreType } from "@plane/types";
import { getComputedDisplayFilters, getComputedDisplayProperties } from "@plane/utils";
// components
import { DisplayFiltersSelection, FiltersDropdown } from "@/components/issues/issue-layouts/filters";
import { WorkspaceLevelWorkItemFiltersHOC } from "@/components/work-item-filters/filters-hoc/workspace-level";
// plane web imports
import { WorkItemFiltersRow } from "@/components/work-item-filters/filters-row";

type Props = {
  handleFormSubmit: (values: Partial<IWorkspaceView>) => Promise<void>;
  handleClose: () => void;
  data?: IWorkspaceView;
  preLoadedData?: Partial<IWorkspaceView>;
  workspaceSlug: string;
};

const DEFAULT_VALUES: Partial<IWorkspaceView> = {
  name: "",
  description: "",
  display_properties: getComputedDisplayProperties(),
  display_filters: getComputedDisplayFilters({
    layout: EIssueLayoutTypes.SPREADSHEET,
    order_by: "-created_at",
  }),
};

export const WorkspaceViewForm = observer(function WorkspaceViewForm(props: Props) {
  const { handleFormSubmit, handleClose, data, preLoadedData, workspaceSlug } = props;
  // i18n
  const { t } = useTranslation();
  // form info
  const defaultValues = {
    ...DEFAULT_VALUES,
    ...preLoadedData,
    ...data,
  };
  const {
    formState: { errors, isSubmitting },
    handleSubmit,
    control,
    getValues,
  } = useForm<IWorkspaceView>({
    defaultValues,
  });
  // derived values
  const workItemFilters: IIssueFilters = {
    richFilters: getValues("rich_filters"),
    displayFilters: getValues("display_filters"),
    displayProperties: getValues("display_properties"),
    kanbanFilters: undefined,
  };

  // PROJECTZERO-PATCH(W24) begin
  const { nameField, sharingField, readOnly, save } = useViewForm(data, preLoadedData);
  const handleCreateUpdateView = (formData: IWorkspaceView) =>
    save((fields) =>
      handleFormSubmit({
        ...fields,
        description: formData.description,
        ...settingsPayload(data, formData),
      })
    );
  // PROJECTZERO-PATCH(W24) end

  return (
    <form className="flex min-h-0 flex-1 flex-col" onSubmit={handleSubmit(handleCreateUpdateView)}>
      <fieldset className="min-h-0 min-w-0 space-y-5 overflow-y-auto p-5" disabled={readOnly || isSubmitting}>
        {/* PROJECTZERO-PATCH(W24) */}
        <h3 className="text-h5-medium text-secondary">
          {readOnly ? t("pz-views:details") : data ? t("view.update.label") : t("view.create.label")}
        </h3>
        <div className="space-y-3">
          <div className="space-y-1">
            {nameField} {/* PROJECTZERO-PATCH(W24) */}
          </div>
          <div>
            <Controller
              name="description"
              control={control}
              render={({ field: { value, onChange } }) => (
                <TextAreaField
                  size="lg"
                  autoResize
                  maxRows={8}
                  error={errors?.description?.message}
                  id="description"
                  name="description"
                  value={value}
                  placeholder={t("common.description")}
                  aria-label={t("common.description")}
                  onChange={onChange}
                />
              )}
            />
          </div>
          {sharingField} {/* PROJECTZERO-PATCH(W24) */}
          {!data?.pz?.filters_limited && (!data || data.pz?.is_mine) && (
            <Controller
              control={control}
              name="display_filters"
              render={({ field }) => <ReaderControls display={field.value} onChange={field.onChange} workspace />}
            />
          )}{" "}
          {/* PROJECTZERO-PATCH(W42) */}
          {/* PROJECTZERO-PATCH(W24) begin */}
          {data?.pz?.filters_limited ? (
            <LimitedViewNotice />
          ) : (
            <>
              <div className="flex gap-2">
                {/* display filters dropdown */}
                <Controller
                  control={control}
                  name="display_filters"
                  render={({ field: { onChange: onDisplayFiltersChange, value: displayFilters } }) => (
                    <Controller
                      control={control}
                      name="display_properties"
                      render={({ field: { onChange: onDisplayPropertiesChange, value: displayProperties } }) => (
                        <>
                          {/* PROJECTZERO-PATCH(W42) begin */}
                          <LayoutDropDown
                            value={displayFilters.layout ?? EIssueLayoutTypes.SPREADSHEET}
                            onChange={(layout) => onDisplayFiltersChange({ ...displayFilters, layout })}
                          />
                          <FiltersDropdown title={t("common.display")}>
                            <DisplayFiltersSelection
                              layoutDisplayFiltersOptions={
                                ISSUE_DISPLAY_FILTERS_BY_PAGE.my_issues.layoutOptions[
                                  (displayFilters.layout as EIssueLayoutTypes) ?? EIssueLayoutTypes.SPREADSHEET
                                ]
                              }
                              displayFilters={displayFilters ?? {}}
                              handleDisplayFiltersUpdate={(
                                updatedDisplayFilter: Partial<IIssueDisplayFilterOptions>
                              ) => {
                                onDisplayFiltersChange({
                                  ...displayFilters,
                                  ...updatedDisplayFilter,
                                });
                              }}
                              displayProperties={displayProperties ?? {}}
                              handleDisplayPropertiesUpdate={(
                                updatedDisplayProperties: Partial<IIssueDisplayProperties>
                              ) => {
                                onDisplayPropertiesChange({
                                  ...displayProperties,
                                  ...updatedDisplayProperties,
                                });
                              }}
                            />
                          </FiltersDropdown>
                          {/* PROJECTZERO-PATCH(W42) end */}
                        </>
                      )}
                    />
                  )}
                />
              </div>
              <div>
                {/* filters dropdown */}
                <Controller
                  control={control}
                  name="rich_filters"
                  render={({ field: { onChange: onFiltersChange } }) => (
                    <WorkspaceLevelWorkItemFiltersHOC
                      entityId={data?.id}
                      entityType={EIssuesStoreType.GLOBAL}
                      filtersToShowByLayout={ISSUE_DISPLAY_FILTERS_BY_PAGE.my_issues.filters}
                      initialWorkItemFilters={workItemFilters}
                      isTemporary
                      updateFilters={(updateFilters) => onFiltersChange(updateFilters)}
                      showOnMount
                      workspaceSlug={workspaceSlug}
                    >
                      {({ filter: workspaceViewWorkItemsFilter }) =>
                        workspaceViewWorkItemsFilter && (
                          <WorkItemFiltersRow filter={workspaceViewWorkItemsFilter} variant="modal" />
                        )
                      }
                    </WorkspaceLevelWorkItemFiltersHOC>
                  )}
                />
              </div>
            </>
          )}
          {/* PROJECTZERO-PATCH(W24) end */}
        </div>
      </fieldset>
      <div className="flex items-center justify-end gap-2 border-t-[0.5px] border-subtle px-5 py-4">
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={readOnly ? t("close") : t("common.cancel")}
          onClick={handleClose}
        />
        {!readOnly && (
          <Button
            variant="primary"
            size="sm"
            stretch="auto"
            type="submit"
            label={
              data
                ? isSubmitting
                  ? t("common.updating")
                  : t("view.update.label")
                : isSubmitting
                  ? t("common.creating")
                  : t("view.create.label")
            }
            loading={isSubmitting}
          />
        )}
      </div>
    </form>
  );
});
