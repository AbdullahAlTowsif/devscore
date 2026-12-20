"use client";

import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/apiClient";
import { resolvePostAuthPath } from "@/lib/auth-route";
import { ApiError } from "@/lib/errors";
import { cn } from "@/lib/utils";
import type { User } from "@/types/auth";

interface GoogleCredentialResponse {
  credential?: string;
}

interface GoogleIdConfiguration {
  client_id: string;
  callback: (response: GoogleCredentialResponse) => void;
  auto_select?: boolean;
  cancel_on_tap_outside?: boolean;
  ux_mode?: "popup" | "redirect";
}

interface GoogleButtonConfiguration {
  type?: "standard" | "icon";
  theme?: "outline" | "filled_blue" | "filled_black";
  size?: "large" | "medium" | "small";
  text?: "signin_with" | "signup_with" | "continue_with" | "signin";
  shape?: "rectangular" | "pill" | "circle" | "square";
  logo_alignment?: "left" | "center";
  width?: number;
}

interface GoogleAccountsId {
  initialize: (config: GoogleIdConfiguration) => void;
  renderButton: (parent: HTMLElement, options: GoogleButtonConfiguration) => void;
}

interface GoogleIdentity {
  accounts: { id: GoogleAccountsId };
}

declare global {
  interface Window {
    google?: GoogleIdentity;
  }
}

type SocialRole = "candidate" | "recruiter";

const GOOGLE_SCRIPT_ID = "google-identity-services";
let googleScriptPromise: Promise<void> | null = null;

function loadGoogleIdentityScript(): Promise<void> {
  if (typeof window === "undefined") {
    return Promise.resolve();
  }
  if (window.google?.accounts?.id) {
    return Promise.resolve();
  }
  if (googleScriptPromise) {
    return googleScriptPromise;
  }
  googleScriptPromise = new Promise<void>((resolve, reject) => {
    const existing = document.getElementById(
      GOOGLE_SCRIPT_ID
    ) as HTMLScriptElement | null;
    if (existing) {
      if (window.google?.accounts?.id) {
        resolve();
        return;
      }
      existing.addEventListener("load", () => resolve(), { once: true });
      existing.addEventListener(
        "error",
        () => reject(new Error("Google Identity script failed to load.")),
        { once: true }
      );
      return;
    }
    const script = document.createElement("script");
    script.id = GOOGLE_SCRIPT_ID;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.addEventListener("load", () => resolve(), { once: true });
    script.addEventListener(
      "error",
      () => reject(new Error("Google Identity script failed to load.")),
      { once: true }
    );
    document.head.appendChild(script);
  }).catch((error: unknown) => {
    googleScriptPromise = null;
    throw error;
  });
  return googleScriptPromise;
}

interface GoogleAuthButtonProps {
  /** Role to send for sign-up; omitted on login so new users are prompted. */
  role?: SocialRole;
  signup?: boolean;
  nextPath?: string;
}

export function GoogleAuthButton({
  role,
  signup = false,
  nextPath,
}: GoogleAuthButtonProps) {
  const router = useRouter();
  const clientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID;
  const containerRef = useRef<HTMLDivElement>(null);
  const roleRef = useRef<SocialRole | undefined>(role);

  const [scriptLoading, setScriptLoading] = useState(Boolean(clientId));
  const [scriptError, setScriptError] = useState(false);
  const [pending, setPending] = useState(false);
  const [rolePrompt, setRolePrompt] = useState(false);
  const [pendingCredential, setPendingCredential] = useState<string | null>(null);
  const [selectedRole, setSelectedRole] = useState<SocialRole>(role ?? "candidate");

  const submitRef = useRef<(credential: string, chosenRole?: SocialRole) => void>(
    () => undefined
  );

  useEffect(() => {
    roleRef.current = role;
  }, [role]);

  async function submitGoogle(
    credential: string,
    chosenRole?: SocialRole
  ): Promise<void> {
    setPending(true);
    try {
      const roleToSend = chosenRole ?? roleRef.current;
      const body = roleToSend
        ? { id_token: credential, role: roleToSend }
        : { id_token: credential };
      const { user } = await apiClient<{ user: User }>("/auth/google", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setRolePrompt(false);
      setPendingCredential(null);
      toast.success("Signed in with Google.");
      router.push(resolvePostAuthPath(user.role, nextPath));
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError) {
        const roleError = error.errors.find((item) => item.field === "role");
        if (roleError) {
          setPendingCredential(credential);
          setRolePrompt(true);
          if (chosenRole) {
            toast.error(roleError.message);
          }
          return;
        }
        toast.error(error.message);
      } else {
        toast.error("Google sign-in failed. Please try again.");
      }
    } finally {
      setPending(false);
    }
  }

  useEffect(() => {
    submitRef.current = (credential, chosenRole) => {
      void submitGoogle(credential, chosenRole);
    };
  });

  useEffect(() => {
    if (!clientId) {
      return;
    }
    let cancelled = false;
    loadGoogleIdentityScript()
      .then(() => {
        const container = containerRef.current;
        const googleId = window.google?.accounts?.id;
        if (cancelled || !container || !googleId) {
          return;
        }
        googleId.initialize({
          client_id: clientId,
          ux_mode: "popup",
          callback: (response) => {
            if (response.credential) {
              submitRef.current(response.credential, roleRef.current);
            } else {
              toast.error("Google did not return a credential. Please try again.");
            }
          },
        });
        container.innerHTML = "";
        const measuredWidth = container.clientWidth || 320;
        googleId.renderButton(container, {
          type: "standard",
          theme: "outline",
          size: "large",
          text: signup ? "signup_with" : "continue_with",
          shape: "rectangular",
          logo_alignment: "left",
          width: Math.max(200, Math.min(measuredWidth, 400)),
        });
        setScriptLoading(false);
      })
      .catch(() => {
        if (!cancelled) {
          setScriptError(true);
          setScriptLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [clientId, signup]);

  if (!clientId) {
    return (
      <div className="space-y-1.5">
        <Button type="button" variant="outline" className="w-full" disabled>
          Continue with Google
        </Button>
        <p className="text-center text-xs text-muted-foreground">
          Google sign-in is not configured for this environment.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {scriptError ? (
        <div className="space-y-1.5">
          <Button type="button" variant="outline" className="w-full" disabled>
            Continue with Google
          </Button>
          <p className="text-center text-xs text-destructive" role="alert">
            Google sign-in is temporarily unavailable. Please use email and
            password.
          </p>
        </div>
      ) : (
        <div
          ref={containerRef}
          className="flex w-full justify-center"
          aria-busy={scriptLoading || pending}
        />
      )}
      {scriptLoading && !scriptError ? (
        <p className="text-center text-xs text-muted-foreground">
          Loading Google sign-in…
        </p>
      ) : null}

      {rolePrompt ? (
        <div
          role="group"
          aria-label="Choose your account type"
          className="space-y-3 rounded-lg border p-4"
        >
          <div className="space-y-1">
            <p className="text-sm font-medium">How will you use DevScore?</p>
            <p className="text-xs text-muted-foreground">
              This Google account is new. Choose Candidate or Recruiter to finish
              creating your account.
            </p>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {(["candidate", "recruiter"] as const).map((option) => {
              const active = selectedRole === option;
              return (
                <button
                  key={option}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setSelectedRole(option)}
                  className={cn(
                    "rounded-md border px-3 py-2 text-left text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    active ? "border-primary bg-accent" : "hover:bg-accent/60"
                  )}
                >
                  {option === "candidate" ? "Candidate" : "Recruiter"}
                  <span className="mt-0.5 block text-xs font-normal text-muted-foreground">
                    {option === "candidate"
                      ? "Take assessments"
                      : "Create assessments"}
                  </span>
                </button>
              );
            })}
          </div>
          <div className="flex gap-2">
            <Button
              type="button"
              onClick={() => {
                if (pendingCredential) {
                  void submitGoogle(pendingCredential, selectedRole);
                }
              }}
              disabled={pending}
            >
              {pending ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : null}
              {pending ? "Continuing..." : "Continue"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setRolePrompt(false);
                setPendingCredential(null);
              }}
              disabled={pending}
            >
              Cancel
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
