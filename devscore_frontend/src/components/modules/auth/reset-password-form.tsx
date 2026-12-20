"use client";

import { useForm } from "@tanstack/react-form";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import { resetPasswordSchema } from "@/lib/validations/auth";

interface ResetPasswordFormProps {
  token?: string;
}

export function ResetPasswordForm({ token }: ResetPasswordFormProps) {
  const router = useRouter();
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [tokenError, setTokenError] = useState<string | null>(null);

  const form = useForm({
    defaultValues: {
      password: "",
      password_confirm: "",
    },
    validators: {
      onChange: resetPasswordSchema,
    },
    onSubmit: async ({ value }) => {
      if (!token) {
        return;
      }
      setServerErrors({});
      try {
        await apiClient<Record<string, never>>("/auth/reset-password", {
          method: "POST",
          body: JSON.stringify({ token, ...value }),
        });
        toast.success("Password reset successfully. You can now log in.");
        router.push("/login?reset=1");
      } catch (error) {
        if (error instanceof ApiError) {
          const mapped = mapApiErrors(error);
          if (mapped.token) {
            setTokenError(mapped.token);
          }
          setServerErrors(mapped);
          toast.error(error.message);
        } else {
          toast.error("Could not reset your password. Please try again.");
        }
      }
    },
  });

  if (!token || tokenError) {
    return (
      <div className="space-y-4">
        <div
          role="alert"
          className="space-y-1 rounded-lg border border-destructive/40 bg-destructive/5 p-4 text-sm"
        >
          <p className="font-medium">This reset link is invalid or expired</p>
          <p className="text-muted-foreground">
            {tokenError ??
              "This password reset link is missing or incomplete. Request a new link to continue."}
          </p>
        </div>
        <Button asChild className="w-full">
          <Link href="/forgot-password">Request a new reset link</Link>
        </Button>
        <p className="text-center text-sm text-muted-foreground">
          <Link href="/login" className="font-medium text-foreground underline">
            Back to login
          </Link>
        </p>
      </div>
    );
  }

  const fields: Array<{
    name: "password" | "password_confirm";
    label: string;
    autoComplete: string;
  }> = [
    {
      name: "password",
      label: "New password",
      autoComplete: "new-password",
    },
    {
      name: "password_confirm",
      label: "Confirm new password",
      autoComplete: "new-password",
    },
  ];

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
        {fields.map((item) => (
          <form.Field key={item.name} name={item.name}>
            {(field) => {
              const error =
                serverErrors[item.name] ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <label
                    htmlFor={`reset-${item.name}`}
                    className="text-sm font-medium"
                  >
                    {item.label}
                  </label>
                  <Input
                    id={`reset-${item.name}`}
                    type="password"
                    autoComplete={item.autoComplete}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      if (serverErrors[item.name]) {
                        setServerErrors((prev) => ({
                          ...prev,
                          [item.name]: "",
                        }));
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
        ))}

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
              {isSubmitting ? "Resetting password..." : "Reset password"}
            </Button>
          )}
        </form.Subscribe>
      </form>

      <p className="text-center text-sm text-muted-foreground">
        <Link href="/login" className="font-medium text-foreground underline">
          Back to login
        </Link>
      </p>
    </div>
  );
}
