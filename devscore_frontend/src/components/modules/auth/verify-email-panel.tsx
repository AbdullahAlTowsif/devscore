"use client";

import { useForm } from "@tanstack/react-form";
import { CheckCircle2, Loader2, Mail, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import { emailOnlySchema } from "@/lib/validations/auth";
import type { User } from "@/types/auth";

interface VerifyEmailPanelProps {
  token?: string;
  email?: string;
  sent?: boolean;
}

export function VerifyEmailPanel({
  token,
  email = "",
  sent = false,
}: VerifyEmailPanelProps) {
  const [verified, setVerified] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const [resendSent, setResendSent] = useState(false);
  const [resendErrors, setResendErrors] = useState<Record<string, string>>({});

  const resendForm = useForm({
    defaultValues: { email },
    validators: {
      onChange: emailOnlySchema,
    },
    onSubmit: async ({ value }) => {
      setResendErrors({});
      setResendSent(false);
      try {
        await apiClient<Record<string, never>>("/auth/resend-verification", {
          method: "POST",
          body: JSON.stringify(value),
        });
        setResendSent(true);
        toast.success(
          "If an account exists for that email, a verification email has been sent."
        );
      } catch (error) {
        if (error instanceof ApiError) {
          setResendErrors(mapApiErrors(error));
          toast.error(error.message);
        } else {
          toast.error("Could not resend the verification email.");
        }
      }
    },
  });

  async function handleVerify() {
    if (!token || verifying) {
      return;
    }
    setVerifying(true);
    setVerifyError(null);
    try {
      await apiClient<{ user: User }>("/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
      setVerified(true);
      toast.success("Email verified successfully.");
    } catch (error) {
      if (error instanceof ApiError) {
        const message = mapApiErrors(error).token ?? error.message;
        setVerifyError(message);
        toast.error(message);
      } else {
        setVerifyError("Could not verify this link. Please try again.");
        toast.error("Could not verify this link. Please try again.");
      }
    } finally {
      setVerifying(false);
    }
  }

  if (verified) {
    return (
      <div className="space-y-4">
        <div
          role="status"
          className="flex items-start gap-3 rounded-lg border border-success/40 bg-success/10 p-4"
        >
          <CheckCircle2
            className="mt-0.5 size-5 shrink-0 text-success"
            aria-hidden="true"
          />
          <div className="space-y-1 text-sm">
            <p className="font-medium">Your email is verified</p>
            <p className="text-muted-foreground">
              You can now log in to your DevScore account.
            </p>
          </div>
        </div>
        <Button asChild className="w-full">
          <Link href="/login?verified=1">Continue to login</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {sent ? (
        <div
          role="status"
          className="flex items-start gap-3 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
        >
          <Mail className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-medium">Check your inbox</p>
            <p className="text-muted-foreground">
              We sent a verification link
              {email ? (
                <>
                  {" "}
                  to <span className="font-medium text-foreground">{email}</span>
                </>
              ) : null}
              . Open the link in your email and click the verify button on this
              page.
            </p>
          </div>
        </div>
      ) : null}

      {token ? (
        <div className="space-y-3">
          <div className="flex items-start gap-3 rounded-lg border p-3 text-sm">
            <ShieldCheck
              className="mt-0.5 size-4 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
            <p className="text-muted-foreground">
              For your security, the link is not used automatically. Click the
              button below to confirm your email address.
            </p>
          </div>
          {verifyError ? (
            <p role="alert" className="text-sm text-destructive">
              {verifyError}
            </p>
          ) : null}
          <Button
            type="button"
            className="w-full"
            onClick={() => void handleVerify()}
            disabled={verifying}
          >
            {verifying ? (
              <Loader2 className="size-4 animate-spin" aria-hidden="true" />
            ) : null}
            {verifying ? "Verifying..." : "Verify email"}
          </Button>
        </div>
      ) : !sent ? (
        <p role="alert" className="text-sm text-destructive">
          This verification link is missing or incomplete. Request a new link
          below.
        </p>
      ) : null}

      <div className="space-y-2 border-t pt-5">
        <div className="space-y-1">
          <p className="text-sm font-medium">
            {verifyError ? "Request a new verification link" : "Need a new link?"}
          </p>
          <p className="text-xs text-muted-foreground">
            Enter your email and we&apos;ll send a fresh verification link if the
            account still needs verification.
          </p>
        </div>

        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            event.stopPropagation();
            void resendForm.handleSubmit();
          }}
          className="space-y-3"
        >
          <resendForm.Field name="email">
            {(field) => {
              const error =
                resendErrors.email ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <label
                    htmlFor="resend-verification-email"
                    className="text-sm font-medium"
                  >
                    Email
                  </label>
                  <Input
                    id="resend-verification-email"
                    type="email"
                    autoComplete="email"
                    placeholder="you@example.com"
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      if (resendErrors.email) {
                        setResendErrors((prev) => ({ ...prev, email: "" }));
                      }
                      if (resendSent) {
                        setResendSent(false);
                      }
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                  />
                  {error ? (
                    <p className="text-sm text-destructive">{error}</p>
                  ) : null}
                </div>
              );
            }}
          </resendForm.Field>

          {resendErrors.non_field_errors ? (
            <p className="text-sm text-destructive">
              {resendErrors.non_field_errors}
            </p>
          ) : null}

          {resendSent ? (
            <p role="status" className="text-sm text-muted-foreground">
              If an account exists for that email, a verification email has been
              sent.
            </p>
          ) : null}

          <resendForm.Subscribe
            selector={(state) => [state.canSubmit, state.isSubmitting] as const}
          >
            {([canSubmit, isSubmitting]) => (
              <Button
                type="submit"
                variant="outline"
                className="w-full"
                disabled={!canSubmit || isSubmitting}
              >
                {isSubmitting ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                ) : null}
                {isSubmitting ? "Sending..." : "Resend verification email"}
              </Button>
            )}
          </resendForm.Subscribe>
        </form>
      </div>

      <p className="text-center text-sm text-muted-foreground">
        Already verified?{" "}
        <Link href="/login" className="font-medium text-foreground underline">
          Log in
        </Link>
      </p>
    </div>
  );
}
