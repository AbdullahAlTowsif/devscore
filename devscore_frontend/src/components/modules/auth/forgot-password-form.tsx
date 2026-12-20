"use client";

import { useForm } from "@tanstack/react-form";
import { CheckCircle2, Loader2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import { forgotPasswordSchema } from "@/lib/validations/auth";

export function ForgotPasswordForm() {
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [sent, setSent] = useState(false);

  const form = useForm({
    defaultValues: { email: "" },
    validators: {
      onChange: forgotPasswordSchema,
    },
    onSubmit: async ({ value }) => {
      setServerErrors({});
      try {
        await apiClient<Record<string, never>>("/auth/forgot-password", {
          method: "POST",
          body: JSON.stringify(value),
        });
        setSent(true);
        toast.success(
          "If an account exists for that email, a password reset link has been sent."
        );
      } catch (error) {
        if (error instanceof ApiError) {
          setServerErrors(mapApiErrors(error));
          toast.error(error.message);
        } else {
          toast.error("Could not request a password reset. Please try again.");
        }
      }
    },
  });

  if (sent) {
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
            <p className="font-medium">Check your email</p>
            <p className="text-muted-foreground">
              If an account exists for that email, a password reset link has
              been sent. The link expires soon, so use it promptly.
            </p>
          </div>
        </div>
        <Button asChild className="w-full">
          <Link href="/login">Back to login</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          event.stopPropagation();
          void form.handleSubmit();
        }}
        className="space-y-4"
      >
        <form.Field name="email">
          {(field) => {
            const error =
              serverErrors.email || firstValidationError(field.state.meta.errors);
            return (
              <div className="space-y-1.5">
                <label htmlFor="forgot-email" className="text-sm font-medium">
                  Email
                </label>
                <Input
                  id="forgot-email"
                  type="email"
                  autoComplete="email"
                  placeholder="you@example.com"
                  value={field.state.value}
                  onChange={(event) => {
                    field.handleChange(event.target.value);
                    if (serverErrors.email) {
                      setServerErrors((prev) => ({ ...prev, email: "" }));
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
        </form.Field>

        {serverErrors.non_field_errors ? (
          <p className="text-sm text-destructive">
            {serverErrors.non_field_errors}
          </p>
        ) : null}

        <form.Subscribe
          selector={(state) => [state.canSubmit, state.isSubmitting] as const}
        >
          {([canSubmit, isSubmitting]) => (
            <Button
              type="submit"
              className="w-full"
              disabled={!canSubmit || isSubmitting}
            >
              {isSubmitting ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : null}
              {isSubmitting ? "Sending..." : "Send reset link"}
            </Button>
          )}
        </form.Subscribe>
      </form>

      <p className="text-center text-sm text-muted-foreground">
        Remembered your password?{" "}
        <Link href="/login" className="font-medium text-foreground underline">
          Back to login
        </Link>
      </p>
    </div>
  );
}
