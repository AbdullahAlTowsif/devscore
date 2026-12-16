"use client";

import { useForm } from "@tanstack/react-form";
import { Building2, Loader2, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/apiClient";
import { ApiError } from "@/lib/errors";
import { cn } from "@/lib/utils";
import { registerSchema } from "@/lib/validations/auth";
import { ROLE_HOME, type User } from "@/types/auth";

function firstError(errors: unknown[]): string | null {
  const first = errors[0];
  if (!first) {
    return null;
  }
  if (typeof first === "string") {
    return first;
  }
  if (typeof first === "object" && first !== null && "message" in first) {
    return String((first as { message: unknown }).message);
  }
  return null;
}

export function RegisterForm() {
  const router = useRouter();
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});

  const form = useForm({
    defaultValues: {
      first_name: "",
      last_name: "",
      email: "",
      role: "candidate" as "candidate" | "recruiter",
      password: "",
      password_confirm: "",
    },
    validators: {
      onChange: registerSchema,
    },
    onSubmit: async ({ value }) => {
      setServerErrors({});
      try {
        const { user } = await apiClient<{ user: User }>("/auth/register", {
          method: "POST",
          body: JSON.stringify(value),
        });
        toast.success("Account created. Welcome to DevScore!");
        router.push(ROLE_HOME[user.role]);
        router.refresh();
      } catch (error) {
        if (error instanceof ApiError) {
          const mapped: Record<string, string> = {};
          for (const fieldError of error.errors) {
            if (!mapped[fieldError.field]) {
              mapped[fieldError.field] = fieldError.message;
            }
          }
          setServerErrors(mapped);
          toast.error(error.message);
        } else {
          toast.error("Something went wrong. Please try again.");
        }
      }
    },
  });

  const textFields: Array<{
    name: "first_name" | "last_name" | "email" | "password" | "password_confirm";
    label: string;
    type: string;
    autoComplete: string;
    placeholder?: string;
  }> = [
    {
      name: "first_name",
      label: "First name",
      type: "text",
      autoComplete: "given-name",
      placeholder: "Alex",
    },
    {
      name: "last_name",
      label: "Last name",
      type: "text",
      autoComplete: "family-name",
      placeholder: "Johnson",
    },
    {
      name: "email",
      label: "Email",
      type: "email",
      autoComplete: "email",
      placeholder: "you@example.com",
    },
    {
      name: "password",
      label: "Password",
      type: "password",
      autoComplete: "new-password",
    },
    {
      name: "password_confirm",
      label: "Confirm password",
      type: "password",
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
        <form.Field name="role">
          {(field) => {
            const error =
              serverErrors.role ?? firstError(field.state.meta.errors);
            const options = [
              {
                value: "candidate" as const,
                label: "Candidate",
                description: "I want to take assessments",
                icon: UserRound,
              },
              {
                value: "recruiter" as const,
                label: "Recruiter",
                description: "I want to hire developers",
                icon: Building2,
              },
            ];
            return (
              <div className="space-y-1.5">
                <span className="text-sm font-medium">I am a</span>
                <div className="grid gap-3 sm:grid-cols-2">
                  {options.map((option) => {
                    const Icon = option.icon;
                    const selected = field.state.value === option.value;
                    return (
                      <button
                        key={option.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => field.handleChange(option.value)}
                        className={cn(
                          "flex items-center gap-3 rounded-lg border p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          selected
                            ? "border-primary bg-accent"
                            : "hover:bg-accent/60"
                        )}
                      >
                        <Icon className="size-5 shrink-0" aria-hidden="true" />
                        <span>
                          <span className="block text-sm font-medium">
                            {option.label}
                          </span>
                          <span className="block text-xs text-muted-foreground">
                            {option.description}
                          </span>
                        </span>
                      </button>
                    );
                  })}
                </div>
                {error ? (
                  <p className="text-sm text-destructive">{error}</p>
                ) : null}
              </div>
            );
          }}
        </form.Field>

        <div className="grid gap-4 sm:grid-cols-2">
          {textFields.slice(0, 2).map((item) => (
            <form.Field key={item.name} name={item.name}>
              {(field) => {
                const error =
                  serverErrors[item.name] ??
                  firstError(field.state.meta.errors);
                return (
                  <div className="space-y-1.5">
                    <label
                      htmlFor={`register-${item.name}`}
                      className="text-sm font-medium"
                    >
                      {item.label}
                    </label>
                    <Input
                      id={`register-${item.name}`}
                      type={item.type}
                      autoComplete={item.autoComplete}
                      placeholder={item.placeholder}
                      value={field.state.value}
                      onChange={(event) => field.handleChange(event.target.value)}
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
        </div>

        {textFields.slice(2).map((item) => (
          <form.Field key={item.name} name={item.name}>
            {(field) => {
              const error =
                serverErrors[item.name] ?? firstError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <label
                    htmlFor={`register-${item.name}`}
                    className="text-sm font-medium"
                  >
                    {item.label}
                  </label>
                  <Input
                    id={`register-${item.name}`}
                    type={item.type}
                    autoComplete={item.autoComplete}
                    placeholder={item.placeholder}
                    value={field.state.value}
                    onChange={(event) => field.handleChange(event.target.value)}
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
          <p className="text-sm text-destructive">{serverErrors.non_field_errors}</p>
        ) : null}

        <form.Subscribe
          selector={(state) => [state.canSubmit, state.isSubmitting] as const}
        >
          {([canSubmit, isSubmitting]) => (
            <Button type="submit" className="w-full" disabled={!canSubmit || isSubmitting}>
              {isSubmitting ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : null}
              {isSubmitting ? "Creating account..." : "Create account"}
            </Button>
          )}
        </form.Subscribe>
      </form>

      <p className="text-center text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-foreground underline">
          Log in
        </Link>
      </p>
    </div>
  );
}
