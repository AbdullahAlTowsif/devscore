"use client";

import { useForm } from "@tanstack/react-form";
import { CheckCircle2, Loader2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { FileUpload } from "@/components/shared/file-upload";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import { companyProfileSchema } from "@/lib/validations/profile";
import {
  COMPANY_SIZE_OPTIONS,
  MAX_IMAGE_BYTES,
  type CompanyProfile,
  type CompanySize,
} from "@/types/profile";

type LogoAction =
  | { kind: "none" }
  | { kind: "upload"; id: string }
  | { kind: "remove" };

function toFormValues(company: CompanyProfile) {
  return {
    name: company.name ?? "",
    website: company.website ?? "",
    industry: company.industry ?? "",
    size: (company.size || "") as CompanySize,
    description: company.description ?? "",
  };
}

export function CompanyProfileForm({
  initialCompany,
  disabled = false,
}: {
  initialCompany: CompanyProfile;
  disabled?: boolean;
}) {
  const [company, setCompany] = useState(initialCompany);
  const [logoAction, setLogoAction] = useState<LogoAction>({ kind: "none" });
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  const [confirmLogoOpen, setConfirmLogoOpen] = useState(false);

  const form = useForm({
    defaultValues: toFormValues(initialCompany),
    validators: {
      onChange: companyProfileSchema,
      onSubmit: companyProfileSchema,
    },
    onSubmit: async ({ value }) => {
      setServerErrors({});
      setSaved(false);

      const payload: Record<string, unknown> = {
        name: value.name.trim(),
        website: value.website.trim(),
        industry: value.industry.trim(),
        size: value.size,
        description: value.description.trim(),
      };
      if (logoAction.kind === "upload") {
        payload.logo_upload_id = logoAction.id;
      } else if (logoAction.kind === "remove") {
        payload.logo_upload_id = null;
      }

      try {
        const updated = await apiClient<CompanyProfile>("/companies/me", {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        setCompany(updated);
        setLogoAction({ kind: "none" });
        form.reset(toFormValues(updated));
        setSaved(true);
        toast.success("Company profile updated.");
      } catch (error) {
        if (error instanceof ApiError) {
          setServerErrors(mapApiErrors(error));
          toast.error(error.message);
        } else {
          toast.error("Could not update the company profile. Please try again.");
        }
      }
    },
  });

  function clearServerError(name: string) {
    setServerErrors((prev) => {
      if (!prev[name]) {
        return prev;
      }
      const next = { ...prev };
      delete next[name];
      return next;
    });
  }

  const currentLogoUrl =
    logoAction.kind === "remove" ? null : (company.logo?.url ?? null);
  const pendingLogoId = logoAction.kind === "upload" ? logoAction.id : null;

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        event.stopPropagation();
        void form.handleSubmit();
      }}
      className="space-y-6"
    >
      <Card>
        <CardHeader>
          <CardTitle>Company profile</CardTitle>
          <CardDescription>
            This information is shown to candidates on your assessments and
            invitations.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {saved ? (
            <div
              role="status"
              className="flex items-start gap-2 rounded-lg border border-success/40 bg-success/10 p-3 text-sm"
            >
              <CheckCircle2
                className="mt-0.5 size-4 shrink-0 text-success"
                aria-hidden="true"
              />
              <p>Company profile updated.</p>
            </div>
          ) : null}

          <div className="space-y-2">
            <Label>Company logo</Label>
            <FileUpload
              purpose="company_logo"
              accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
              maxBytes={MAX_IMAGE_BYTES}
              mode="image"
              disabled={disabled}
              currentUrl={currentLogoUrl}
              pendingUploadId={pendingLogoId}
              description="JPG, PNG or WebP up to 2 MB."
              onUploaded={(uploadId) => {
                setLogoAction({ kind: "upload", id: uploadId });
                clearServerError("logo_upload_id");
                setSaved(false);
              }}
              onClearPending={() => setLogoAction({ kind: "none" })}
            />
            {!disabled && company.logo && logoAction.kind === "none" ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="text-destructive hover:text-destructive"
                onClick={() => setConfirmLogoOpen(true)}
              >
                <X className="size-4" aria-hidden="true" />
                Remove current logo
              </Button>
            ) : null}
            {logoAction.kind === "remove" ? (
              <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                <span>Your logo will be removed when you save.</span>
                <Button
                  type="button"
                  variant="link"
                  size="sm"
                  className="h-auto p-0"
                  onClick={() => setLogoAction({ kind: "none" })}
                >
                  Undo
                </Button>
              </div>
            ) : null}
            {serverErrors.logo_upload_id ? (
              <p role="alert" className="text-sm text-destructive">
                {serverErrors.logo_upload_id}
              </p>
            ) : null}
          </div>

          <form.Field name="name">
            {(field) => {
              const error =
                serverErrors.name ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="company-name">Company name</Label>
                  <Input
                    id="company-name"
                    maxLength={200}
                    disabled={disabled}
                    placeholder="Acme Inc."
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      clearServerError("name");
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={error ? "company-name-error" : undefined}
                  />
                  {error ? (
                    <p
                      id="company-name-error"
                      className="text-sm text-destructive"
                    >
                      {error}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>

          <div className="grid gap-4 sm:grid-cols-2">
            <form.Field name="website">
              {(field) => {
                const error =
                  serverErrors.website ||
                  firstValidationError(field.state.meta.errors);
                return (
                  <div className="space-y-1.5">
                    <Label htmlFor="company-website">Website</Label>
                    <Input
                      id="company-website"
                      type="url"
                      maxLength={255}
                      placeholder="https://acme.example"
                      disabled={disabled}
                      value={field.state.value}
                      onChange={(event) => {
                        field.handleChange(event.target.value);
                        clearServerError("website");
                        setSaved(false);
                      }}
                      onBlur={field.handleBlur}
                      aria-invalid={Boolean(error)}
                      aria-describedby={
                        error ? "company-website-error" : undefined
                      }
                    />
                    {error ? (
                      <p
                        id="company-website-error"
                        className="text-sm text-destructive"
                      >
                        {error}
                      </p>
                    ) : null}
                  </div>
                );
              }}
            </form.Field>

            <form.Field name="industry">
              {(field) => {
                const error =
                  serverErrors.industry ||
                  firstValidationError(field.state.meta.errors);
                return (
                  <div className="space-y-1.5">
                    <Label htmlFor="company-industry">Industry</Label>
                    <Input
                      id="company-industry"
                      maxLength={100}
                      placeholder="Software development"
                      disabled={disabled}
                      value={field.state.value}
                      onChange={(event) => {
                        field.handleChange(event.target.value);
                        clearServerError("industry");
                        setSaved(false);
                      }}
                      onBlur={field.handleBlur}
                      aria-invalid={Boolean(error)}
                      aria-describedby={
                        error ? "company-industry-error" : undefined
                      }
                    />
                    {error ? (
                      <p
                        id="company-industry-error"
                        className="text-sm text-destructive"
                      >
                        {error}
                      </p>
                    ) : null}
                  </div>
                );
              }}
            </form.Field>
          </div>

          <form.Field name="size">
            {(field) => {
              const error =
                serverErrors.size ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="company-size">Company size</Label>
                  <Select
                    id="company-size"
                    disabled={disabled}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value as CompanySize);
                      clearServerError("size");
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={error ? "company-size-error" : undefined}
                  >
                    {COMPANY_SIZE_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                  {error ? (
                    <p
                      id="company-size-error"
                      className="text-sm text-destructive"
                    >
                      {error}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>

          <form.Field name="description">
            {(field) => {
              const error =
                serverErrors.description ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="company-description">Description</Label>
                  <Textarea
                    id="company-description"
                    rows={5}
                    maxLength={2000}
                    placeholder="Tell candidates about your company and what you build."
                    disabled={disabled}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      clearServerError("description");
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error ? "company-description-error" : undefined
                    }
                  />
                  <div className="flex justify-between gap-2">
                    <div>
                      {error ? (
                        <p
                          id="company-description-error"
                          className="text-sm text-destructive"
                        >
                          {error}
                        </p>
                      ) : null}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {field.state.value.length}/2000
                    </p>
                  </div>
                </div>
              );
            }}
          </form.Field>

          {serverErrors.non_field_errors ? (
            <p role="alert" className="text-sm text-destructive">
              {serverErrors.non_field_errors}
            </p>
          ) : null}

          {!disabled ? (
            <div className="flex items-center justify-end gap-3">
              <form.Subscribe
                selector={(state) =>
                  [state.canSubmit, state.isSubmitting] as const
                }
              >
                {([canSubmit, isSubmitting]) => (
                  <Button type="submit" disabled={!canSubmit || isSubmitting}>
                    {isSubmitting ? (
                      <Loader2
                        className="size-4 animate-spin"
                        aria-hidden="true"
                      />
                    ) : null}
                    {isSubmitting
                      ? "Saving company profile..."
                      : "Save company profile"}
                  </Button>
                )}
              </form.Subscribe>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <ConfirmDialog
        open={confirmLogoOpen}
        onOpenChange={setConfirmLogoOpen}
        title="Remove company logo?"
        description="Your current logo will be deleted after you save changes. You can upload a new logo at any time."
        confirmLabel="Remove logo"
        variant="destructive"
        onConfirm={() => {
          setLogoAction({ kind: "remove" });
          setConfirmLogoOpen(false);
          setSaved(false);
        }}
      />
    </form>
  );
}
