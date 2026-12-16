"use client";

import { useForm } from "@tanstack/react-form";
import { Building2, Loader2, ShieldCheck, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/apiClient";
import { ApiError } from "@/lib/errors";
import { loginSchema } from "@/lib/validations/auth";
import { ROLE_HOME, type User, type UserRole } from "@/types/auth";

interface LoginFormProps {
  nextPath?: string;
}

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

function resolveTarget(role: UserRole, nextPath?: string): string {
  const home = ROLE_HOME[role];
  if (
    nextPath &&
    nextPath.startsWith("/") &&
    !nextPath.startsWith("//") &&
    (nextPath === home || nextPath.startsWith(`${home}/`))
  ) {
    return nextPath;
  }
  return home;
}

const DEMO_ROLES: Array<{
  role: UserRole;
  label: string;
  description: string;
  icon: typeof ShieldCheck;
}> = [
  {
    role: "admin",
    label: "Admin",
    description: "Manage the platform",
    icon: ShieldCheck,
  },
  {
    role: "recruiter",
    label: "Recruiter",
    description: "Build assessments",
    icon: Building2,
  },
  {
    role: "candidate",
    label: "Candidate",
    description: "Take assessments",
    icon: UserRound,
  },
];

export function LoginForm({ nextPath }: LoginFormProps) {
  const router = useRouter();
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [pendingRole, setPendingRole] = useState<UserRole | null>(null);

  const form = useForm({
    defaultValues: {
      email: "",
      password: "",
    },
    validators: {
      onChange: loginSchema,
    },
    onSubmit: async ({ value }) => {
      setServerErrors({});
      try {
        const { user } = await apiClient<{ user: User }>("/auth/login", {
          method: "POST",
          body: JSON.stringify(value),
        });
        toast.success("Welcome back!");
        router.push(resolveTarget(user.role, nextPath));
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

  async function handleDemoLogin(role: UserRole) {
    setPendingRole(role);
    setServerErrors({});
    try {
      const { user } = await apiClient<{ user: User }>("/auth/demo-login", {
        method: "POST",
        body: JSON.stringify({ role }),
      });
      toast.success(`Logged in as demo ${role}.`);
      router.push(resolveTarget(user.role, nextPath));
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError) {
        toast.error(error.message);
      } else {
        toast.error("Demo login failed. Please try again.");
      }
    } finally {
      setPendingRole(null);
    }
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
              serverErrors.email ?? firstError(field.state.meta.errors);
            return (
              <div className="space-y-1.5">
                <label htmlFor="login-email" className="text-sm font-medium">
                  Email
                </label>
                <Input
                  id="login-email"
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
                  aria-describedby={error ? "login-email-error" : undefined}
                />
                {error ? (
                  <p id="login-email-error" className="text-sm text-destructive">
                    {error}
                  </p>
                ) : null}
              </div>
            );
          }}
        </form.Field>

        <form.Field name="password">
          {(field) => {
            const error =
              serverErrors.password ?? firstError(field.state.meta.errors);
            return (
              <div className="space-y-1.5">
                <label htmlFor="login-password" className="text-sm font-medium">
                  Password
                </label>
                <Input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  value={field.state.value}
                  onChange={(event) => {
                    field.handleChange(event.target.value);
                    if (serverErrors.password) {
                      setServerErrors((prev) => ({ ...prev, password: "" }));
                    }
                  }}
                  onBlur={field.handleBlur}
                  aria-invalid={Boolean(error)}
                  aria-describedby={error ? "login-password-error" : undefined}
                />
                {error ? (
                  <p
                    id="login-password-error"
                    className="text-sm text-destructive"
                  >
                    {error}
                  </p>
                ) : null}
              </div>
            );
          }}
        </form.Field>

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
              {isSubmitting ? "Logging in..." : "Login"}
            </Button>
          )}
        </form.Subscribe>

        <Button type="button" variant="outline" className="w-full" disabled>
          Continue with Google (coming in Step 3)
        </Button>
      </form>

      <div className="relative">
        <div className="absolute inset-0 flex items-center">
          <span className="w-full border-t" />
        </div>
        <div className="relative flex justify-center text-xs uppercase">
          <span className="bg-card px-2 text-muted-foreground">Or</span>
        </div>
      </div>

      <div>
        <p className="mb-3 text-center text-sm font-medium">
          Quick Demo Login
        </p>
        <div className="grid gap-3 sm:grid-cols-3">
          {DEMO_ROLES.map((item) => {
            const Icon = item.icon;
            const isPending = pendingRole === item.role;
            return (
              <button
                key={item.role}
                type="button"
                onClick={() => void handleDemoLogin(item.role)}
                disabled={pendingRole !== null}
                className="flex flex-col items-center gap-1 rounded-lg border bg-background p-3 text-center transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
              >
                {isPending ? (
                  <Loader2 className="size-5 animate-spin" aria-hidden="true" />
                ) : (
                  <Icon className="size-5" aria-hidden="true" />
                )}
                <span className="text-sm font-medium">{item.label}</span>
                <span className="text-xs text-muted-foreground">
                  {item.description}
                </span>
                <span className="mt-1 text-xs font-medium text-primary">
                  {isPending ? "Logging in..." : "Login"}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <p className="text-center text-sm text-muted-foreground">
        Don&apos;t have an account?{" "}
        <Link href="/register" className="font-medium text-foreground underline">
          Create one
        </Link>
      </p>
    </div>
  );
}
