"use client";

import { useForm } from "@tanstack/react-form";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { authKeys } from "@/hooks/useAuth";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import { personalDetailsSchema } from "@/lib/validations/profile";
import type { User } from "@/types/auth";

export function PersonalDetailsForm({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  const disabled = user.is_demo;

  const form = useForm({
    defaultValues: {
      first_name: user.first_name,
      last_name: user.last_name,
    },
    validators: {
      onChange: personalDetailsSchema,
      onSubmit: personalDetailsSchema,
    },
    onSubmit: async ({ value }) => {
      setServerErrors({});
      setSaved(false);
      try {
        const updated = await apiClient<User>("/users/me", {
          method: "PATCH",
          body: JSON.stringify({
            first_name: value.first_name.trim(),
            last_name: value.last_name.trim(),
          }),
        });
        queryClient.setQueryData(authKeys.me, updated);
        form.reset({
          first_name: updated.first_name,
          last_name: updated.last_name,
        });
        setSaved(true);
        router.refresh();
        toast.success("Personal details updated.");
      } catch (error) {
        if (error instanceof ApiError) {
          setServerErrors(mapApiErrors(error));
          toast.error(error.message);
        } else {
          toast.error("Could not update your personal details. Please try again.");
        }
      }
    },
  });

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
      {saved ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
        >
          <CheckCircle2
            className="mt-0.5 size-4 shrink-0 text-success"
            aria-hidden="true"
          />
          <p>Personal details updated.</p>
        </div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2">
        {(
          [
            { name: "first_name", label: "First name", autoComplete: "given-name" },
            { name: "last_name", label: "Last name", autoComplete: "family-name" },
          ] as const
        ).map((item) => (
          <form.Field key={item.name} name={item.name}>
            {(field) => {
              const error =
                serverErrors[item.name] ||
                firstValidationError(field.state.meta.errors);
              const errorId = `profile-${item.name}-error`;
              return (
                <div className="space-y-1.5">
                  <Label htmlFor={`profile-${item.name}`}>{item.label}</Label>
                  <Input
                    id={`profile-${item.name}`}
                    autoComplete={item.autoComplete}
                    disabled={disabled}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      if (serverErrors[item.name]) {
                        setServerErrors((prev) => ({
                          ...prev,
                          [item.name]: "",
                        }));
                      }
                      if (saved) {
                        setSaved(false);
                      }
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={error ? errorId : undefined}
                  />
                  {error ? (
                    <p id={errorId} className="text-sm text-destructive">
                      {error}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>
        ))}
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="profile-email">Email</Label>
        <Input
          id="profile-email"
          type="email"
          value={user.email}
          disabled
          readOnly
        />
        <p className="text-xs text-muted-foreground">
          Your email address is used to sign in and cannot be changed here.
        </p>
      </div>

      {serverErrors.non_field_errors ? (
        <p role="alert" className="text-sm text-destructive">
          {serverErrors.non_field_errors}
        </p>
      ) : null}

      {disabled ? (
        <p className="text-sm text-muted-foreground">
          Demo accounts cannot change their name.
        </p>
      ) : (
        <form.Subscribe
          selector={(state) => [state.canSubmit, state.isSubmitting] as const}
        >
          {([canSubmit, isSubmitting]) => (
            <Button type="submit" disabled={!canSubmit || isSubmitting}>
              {isSubmitting ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : null}
              {isSubmitting ? "Saving..." : "Save personal details"}
            </Button>
          )}
        </form.Subscribe>
      )}
    </form>
  );
}
