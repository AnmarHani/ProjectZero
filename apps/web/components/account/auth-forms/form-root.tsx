/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react"; // PROJECTZERO-PATCH(W110)
import React, { useState } from "react";
import { observer } from "mobx-react";
import { useSearchParams } from "next/navigation";
import { EAuthModes, EAuthSteps } from "@plane/constants";
import type { IEmailCheckData } from "@plane/types";
// helpers
import type { TAuthErrorInfo } from "@/helpers/authentication.helper";
import { authErrorHandler, EAuthenticationErrorCodes, withNextPath } from "@/helpers/authentication.helper";
// hooks
import { useInstance } from "@/hooks/store/use-instance";
import { useAppRouter } from "@/hooks/use-app-router";
// services
import { AuthService } from "@/services/auth.service";
import { invitationSecret } from "@/projectzero/people/invitation-secret"; // PROJECTZERO-PATCH(W16)
// PROJECTZERO-PATCH(W110) begin
import { EErrorAlertType } from "@/helpers/authentication.helper";
import { notAsked } from "@/projectzero/signin/refusal";
// PROJECTZERO-PATCH(W110) end
// local components
import { AuthEmailForm } from "./email";
import { AuthPasswordForm } from "./password";
import { AuthUniqueCodeForm } from "./unique-code";

type TAuthFormRoot = {
  authStep: EAuthSteps;
  authMode: EAuthModes;
  email: string;
  setEmail: (email: string) => void;
  setAuthMode: (authMode: EAuthModes) => void;
  setAuthStep: (authStep: EAuthSteps) => void;
  setErrorInfo: (errorInfo: TAuthErrorInfo | undefined) => void;
  currentAuthMode: EAuthModes;
};

const authService = new AuthService();

export const AuthFormRoot = observer(function AuthFormRoot(props: TAuthFormRoot) {
  const { authStep, authMode, email, setEmail, setAuthMode, setAuthStep, setErrorInfo, currentAuthMode } = props;
  // router
  const router = useAppRouter();
  // query params
  const searchParams = useSearchParams();
  const nextPath = searchParams.get("next_path");
  // states
  const [isExistingEmail, setIsExistingEmail] = useState(false);
  // hooks
  const { config } = useInstance();

  const isSMTPConfigured = config?.is_smtp_configured || false;

  // PROJECTZERO-PATCH(W110) begin
  const showProblem = (message: ReactNode) =>
    setErrorInfo({
      type: EErrorAlertType.BANNER_ALERT,
      code: EAuthenticationErrorCodes.RATE_LIMIT_EXCEEDED,
      title: "",
      message,
    });
  // PROJECTZERO-PATCH(W110) end

  // submit handler- email verification
  const handleEmailVerification = async (data: IEmailCheckData) => {
    setEmail(data.email);
    setErrorInfo(undefined);
    // PROJECTZERO-PATCH(W110) begin: only who has the invitation for this address hears that it has no account
    const asked = { ...data, invitation: invitationSecret() };
    await authService
      .emailCheck(asked)
      // PROJECTZERO-PATCH(W110) end
      .then(async (response) => {
        if (response.existing) {
          // PROJECTZERO-PATCH(W110) begin: whoever came for a new account hears what it takes
          if (currentAuthMode === EAuthModes.SIGN_UP) {
            setAuthMode(EAuthModes.SIGN_IN);
            setErrorInfo(authErrorHandler(EAuthenticationErrorCodes.SIGNUP_DISABLED));
          }
          // PROJECTZERO-PATCH(W110) end
          if (response.status === "MAGIC_CODE") {
            setAuthStep(EAuthSteps.UNIQUE_CODE);
            generateEmailUniqueCode(data.email);
          } else if (response.status === "CREDENTIAL") {
            setAuthStep(EAuthSteps.PASSWORD);
          }
        } else {
          if (currentAuthMode === EAuthModes.SIGN_IN) setAuthMode(EAuthModes.SIGN_UP);
          if (response.status === "MAGIC_CODE") {
            setAuthStep(EAuthSteps.UNIQUE_CODE);
            generateEmailUniqueCode(data.email);
          } else if (response.status === "CREDENTIAL") {
            setAuthStep(EAuthSteps.PASSWORD);
          }
        }
        setIsExistingEmail(response.existing);
      })
      .catch((error) => {
        // PROJECTZERO-PATCH(W110) begin: without an answer there is no code, and this limit is that of the network
        const code = error?.error_code?.toString();
        if (!code || code === EAuthenticationErrorCodes.RATE_LIMIT_EXCEEDED) return showProblem(notAsked(!!code));
        // PROJECTZERO-PATCH(W110) end
        const errorhandler = authErrorHandler(error?.error_code?.toString(), data?.email || undefined);
        if (errorhandler?.type) setErrorInfo(errorhandler);
      });
  };

  const handleEmailClear = () => {
    setAuthMode(currentAuthMode);
    setErrorInfo(undefined);
    setEmail("");
    setAuthStep(EAuthSteps.EMAIL);
    router.push(withNextPath(currentAuthMode === EAuthModes.SIGN_IN ? `/` : "/sign-up"));
  };

  // generating the unique code
  const generateEmailUniqueCode = async (email: string): Promise<{ code: string } | undefined> => {
    if (!isSMTPConfigured) return;
    const payload = { email: email };
    return await authService
      .generateUniqueCode(payload)
      .then(() => ({ code: "" }))
      .catch((error) => {
        const errorhandler = authErrorHandler(error?.error_code?.toString());
        if (errorhandler?.type) setErrorInfo(errorhandler);
        throw error;
      });
  };

  if (authStep === EAuthSteps.EMAIL) {
    return <AuthEmailForm defaultEmail={email} onSubmit={handleEmailVerification} />;
  }
  if (authStep === EAuthSteps.UNIQUE_CODE) {
    return (
      <AuthUniqueCodeForm
        mode={authMode}
        email={email}
        isExistingEmail={isExistingEmail}
        handleEmailClear={handleEmailClear}
        generateEmailUniqueCode={generateEmailUniqueCode}
        showProblem={showProblem} // PROJECTZERO-PATCH(W110)
        nextPath={nextPath || undefined}
      />
    );
  }
  if (authStep === EAuthSteps.PASSWORD) {
    return (
      <AuthPasswordForm
        mode={authMode}
        isSMTPConfigured={isSMTPConfigured}
        email={email}
        handleEmailClear={handleEmailClear}
        handleAuthStep={(step: EAuthSteps) => {
          if (step === EAuthSteps.UNIQUE_CODE) generateEmailUniqueCode(email);
          setAuthStep(step);
        }}
        showProblem={showProblem} // PROJECTZERO-PATCH(W110)
        nextPath={nextPath || undefined}
      />
    );
  }

  return <></>;
});
