"use client";

import { useForm } from "@tanstack/react-form";
import { Building2, CheckCircle2, Loader2, ShieldCheck, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { GoogleAuthButton } from "@/components/modules/auth/google-auth-button";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/apiClient";
import { resolvePostAuthPath } from "@/lib/auth-route";
import {
  ApiError,
  firstValidationError,
  isEmailUnverifiedError,
  mapApiErrors,
} from "@/lib/errors";
import { loginSchema } from "@/lib/validations/auth";
import type { User, UserRole } from "@/types/auth";

interface LoginFormProps {
  nextPath?: string;
  verified?: boolean;
  resetComplete?: boolean;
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

export function LoginForm({
  nextPath,
  verified = false,
  resetComplete = false,
}: LoginFormProps) {
  const router = useRouter();
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [pendingRole, setPendingRole] = useState<UserRole | null>(null);
  const [unverifiedEmail, setUnverifiedEmail] = useState<string | null>(null);
  const [unverifiedMessage, setUnverifiedMessage] = useState("");
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent">(
    "idle"
  );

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
      setUnverifiedEmail(null);
      setUnverifiedMessage("");
      setResendState("idle");
      try {
        const { user } = await apiClient<{ user: User }>("/auth/login", {
          method: "POST",
          body: JSON.stringify(value),
        });
        toast.success("Welcome back!");
        router.push(resolvePostAuthPath(user.role, nextPath));
        router.refresh();
      } catch (error) {
        if (error instanceof ApiError) {
          if (isEmailUnverifiedError(error)) {
            setUnverifiedEmail(value.email.trim());
            setUnverifiedMessage(error.message);
            return;
          }
          setServerErrors(mapApiErrors(error));
          toast.error(error.message);
        } else {
          toast.error("Something went wrong. Please try again.");
        }
      }
    },
  });

  async function handleResendVerification() {
    if (!unverifiedEmail || resendState === "sending") {
      return;
    }
    setResendState("sending");
    try {
      await apiClient<Record<string, never>>("/auth/resend-verification", {
        method: "POST",
        body: JSON.stringify({ email: unverifiedEmail }),
      });
      setResendState("sent");
      toast.success(
        "If an account exists for that email, a verification email has been sent."
      );
    } catch (error) {
      setResendState("idle");
      if (error instanceof ApiError) {
        toast.error(error.message);
      } else {
        toast.error("Could not resend the verification email.");
      }
    }
  }

  async function handleDemoLogin(role: UserRole) {
    setPendingRole(role);
    setServerErrors({});
    try {
      const { user } = await apiClient<{ user: User }>("/auth/demo-login", {
        method: "POST",
        body: JSON.stringify({ role }),
      });
      toast.success(`Logged in as demo ${role}.`);
      router.push(resolvePostAuthPath(user.role, nextPath));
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
      {verified ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
        >
          <CheckCircle2
            className="mt-0.5 size-4 shrink-0 text-success"
            aria-hidden="true"
          />
          <p>Email verified successfully. You can now log in.</p>
        </div>
      ) : null}
      {resetComplete ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
        >
          <CheckCircle2
            className="mt-0.5 size-4 shrink-0 text-success"
            aria-hidden="true"
          />
          <p>Your password has been reset. Log in with your new password.</p>
        </div>
      ) : null}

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
                    if (unverifiedEmail) {
                      setUnverifiedEmail(null);
                      setResendState("idle");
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
              serverErrors.password || firstValidationError(field.state.meta.errors);
            return (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <label
                    htmlFor="login-password"
                    className="text-sm font-medium"
                  >
                    Password
                  </label>
                  <Link
                    href="/forgot-password"
                    className="text-xs font-medium text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
                  >
                    Forgot password?
                  </Link>
                </div>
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
          <p className="text-sm text-destructive">
            {serverErrors.non_field_errors}
          </p>
        ) : null}

        {unverifiedEmail ? (
          <div
            role="alert"
            className="space-y-3 rounded-lg border border-warning/50 bg-warning/10 p-3 text-sm"
          >
            <p>{unverifiedMessage}</p>
            {resendState === "sent" ? (
              <p role="status" className="text-xs text-muted-foreground">
                If an account exists for {unverifiedEmail}, a verification email
                has been sent. Check your inbox for the link.
              </p>
            ) : (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void handleResendVerification()}
                disabled={resendState === "sending"}
              >
                {resendState === "sending" ? (
                  <Loader2
                    className="size-4 animate-spin"
                    aria-hidden="true"
                  />
                ) : null}
                {resendState === "sending"
                  ? "Sending..."
                  : "Resend verification email"}
              </Button>
            )}
          </div>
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
              {isSubmitting ? "Logging in..." : "Login"}
            </Button>
          )}
        </form.Subscribe>
      </form>

      <GoogleAuthButton nextPath={nextPath} />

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
