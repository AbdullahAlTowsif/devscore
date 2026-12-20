"use client";

import { useForm } from "@tanstack/react-form";
import { CheckCircle2, KeyRound, Loader2, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import { changePasswordSchema } from "@/lib/validations/auth";
import { ROLE_HOME, type User } from "@/types/auth";

export function ChangePasswordForm({ user }: { user: User }) {
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [changed, setChanged] = useState(false);
  const home = ROLE_HOME[user.role];

  const form = useForm({
    defaultValues: {
      current_password: "",
      new_password: "",
      new_password_confirm: "",
    },
    validators: {
      onChange: changePasswordSchema,
    },
    onSubmit: async ({ value }) => {
      setServerErrors({});
      setChanged(false);
      try {
        await apiClient<{ user: User }>("/auth/change-password", {
          method: "POST",
          body: JSON.stringify(value),
        });
        setChanged(true);
        form.reset();
        toast.success(
          "Password changed successfully. Other sessions have been signed out."
        );
      } catch (error) {
        if (error instanceof ApiError) {
          setServerErrors(mapApiErrors(error));
          toast.error(error.message);
        } else {
          toast.error("Could not change your password. Please try again.");
        }
      }
    },
  });

  if (user.is_demo) {
    return (
      <div className="space-y-4">
        <div
          role="status"
          className="flex items-start gap-3 rounded-lg border border-warning/50 bg-warning/10 p-4 text-sm"
        >
          <ShieldCheck
            className="mt-0.5 size-5 shrink-0 text-warning"
            aria-hidden="true"
          />
          <div className="space-y-1">
            <p className="font-medium">Demo accounts cannot change passwords</p>
            <p className="text-muted-foreground">
              Demo accounts are shared for exploring DevScore and cannot change
              their password, email, or linked sign-in methods.
            </p>
          </div>
        </div>
        <Button asChild variant="outline">
          <Link href={home}>Back to your workspace</Link>
        </Button>
      </div>
    );
  }

  if (!user.has_password) {
    return (
      <div className="space-y-4">
        <div
          role="status"
          className="flex items-start gap-3 rounded-lg border border-info/40 bg-info/10 p-4 text-sm"
        >
          <KeyRound
            className="mt-0.5 size-5 shrink-0 text-info"
            aria-hidden="true"
          />
          <div className="space-y-1">
            <p className="font-medium">
              You signed in with Google and don&apos;t have a password yet
            </p>
            <p className="text-muted-foreground">
              To add a password to this account, request a password reset link
              for <span className="font-medium text-foreground">{user.email}</span>{" "}
              and choose a new password from that email.
            </p>
          </div>
        </div>
        <Button asChild>
          <Link href="/forgot-password">Set a password</Link>
        </Button>
      </div>
    );
  }

  const fields: Array<{
    name: "current_password" | "new_password" | "new_password_confirm";
    label: string;
    autoComplete: string;
  }> = [
    {
      name: "current_password",
      label: "Current password",
      autoComplete: "current-password",
    },
    {
      name: "new_password",
      label: "New password",
      autoComplete: "new-password",
    },
    {
      name: "new_password_confirm",
      label: "Confirm new password",
      autoComplete: "new-password",
    },
  ];

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        event.stopPropagation();
        void form.handleSubmit();
      }}
      className="space-y-4"
    >
      {changed ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
        >
          <CheckCircle2
            className="mt-0.5 size-4 shrink-0 text-success"
            aria-hidden="true"
          />
          <p>
            Password changed successfully. Other sessions have been signed out.
          </p>
        </div>
      ) : null}

      {fields.map((item) => (
        <form.Field key={item.name} name={item.name}>
          {(field) => {
            const error =
              serverErrors[item.name] ||
              firstValidationError(field.state.meta.errors);
            return (
              <div className="space-y-1.5">
                <label
                  htmlFor={`change-${item.name}`}
                  className="text-sm font-medium"
                >
                  {item.label}
                </label>
                <Input
                  id={`change-${item.name}`}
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
                    if (changed) {
                      setChanged(false);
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
            disabled={!canSubmit || isSubmitting}
          >
            {isSubmitting ? (
              <Loader2 className="size-4 animate-spin" aria-hidden="true" />
            ) : null}
            {isSubmitting ? "Updating password..." : "Change password"}
          </Button>
        )}
      </form.Subscribe>
    </form>
  );
}
