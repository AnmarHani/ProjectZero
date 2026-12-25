/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import { setToast } from "@plane/blocks/toast";
import type { IState, TStateOperationsCallbacks } from "@plane/types";
// components
import { StateForm } from "@/components/project-states";
import { useProjectState } from "@/hooks/store/use-project-state"; // PROJECTZERO-PATCH(W20)

type TStateUpdate = {
  state: IState;
  updateStateCallback: TStateOperationsCallbacks["updateState"];
  handleClose: () => void;
};

export const StateUpdate = observer(function StateUpdate(props: TStateUpdate) {
  const { state, updateStateCallback, handleClose } = props;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  const { stateMap } = useProjectState(); // PROJECTZERO-PATCH(W20): the form changes the stored name, not the translated one
  // states
  const [loader, setLoader] = useState(false);

  const onCancel = () => {
    setLoader(false);
    handleClose();
  };

  const onSubmit = async (formData: Partial<IState>) => {
    if (!state.id) return { status: "error" };

    try {
      await updateStateCallback(state.id, formData);
      setToast({
        type: "success",
        title: "Success!",
        message: "State updated successfully.",
      });
      handleClose();
      return { status: "success" };
    } catch (error) {
      const errorStatus = error as { status: number };
      if (errorStatus?.status === 400) {
        setToast({
          type: "error",
          title: "Error!",
          message: "Another state exists with the same name. Please try again with another name.",
        });
        return { status: "already_exists" };
      } else {
        setToast({
          type: "error",
          title: "Error!",
          message: "State could not be updated. Please try again.",
        });
        return { status: "error" };
      }
    }
  };

  return (
    <StateForm
      data={stateMap[state.id]} // PROJECTZERO-PATCH(W20)
      onSubmit={onSubmit}
      onCancel={onCancel}
      buttonDisabled={loader}
      buttonTitle={t(loader ? "updating" : "update")} // PROJECTZERO-PATCH(W20)
    />
  );
});
