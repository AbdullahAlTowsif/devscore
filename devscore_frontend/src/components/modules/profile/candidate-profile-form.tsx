"use client";

import { useForm } from "@tanstack/react-form";
import {
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { FileUpload } from "@/components/shared/file-upload";
import { TagInput } from "@/components/shared/tag-input";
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
import { Textarea } from "@/components/ui/textarea";
import { apiClient } from "@/lib/apiClient";
import { ApiError, firstValidationError, mapApiErrors } from "@/lib/errors";
import { candidateProfileSchema } from "@/lib/validations/profile";
import type { CandidateProfileValues } from "@/lib/validations/profile";
import {
  MAX_EXPERIENCE,
  MAX_IMAGE_BYTES,
  MAX_LINKS,
  MAX_PDF_BYTES,
  MAX_SKILLS,
  type CandidateExperience,
  type CandidateLink,
  type CandidateProfile,
} from "@/types/profile";

type UploadAction =
  | { kind: "none" }
  | { kind: "upload"; id: string }
  | { kind: "remove" };

const EMPTY_EXPERIENCE: CandidateExperience = {
  company: "",
  title: "",
  start_date: "",
  end_date: "",
  current: false,
  description: "",
};

const EMPTY_LINK: CandidateLink = { label: "", url: "" };

function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function toFormValues(profile: CandidateProfile): CandidateProfileValues {
  return {
    headline: profile.headline ?? "",
    bio: profile.bio ?? "",
    skills: profile.skills ?? [],
    experience: (profile.experience ?? []).map((entry) => ({
      company: entry.company ?? "",
      title: entry.title ?? "",
      start_date: entry.start_date ?? "",
      end_date: entry.end_date ?? "",
      current: Boolean(entry.current),
      description: entry.description ?? "",
    })),
    links: (profile.links ?? []).map((link) => ({
      label: link.label ?? "",
      url: link.url ?? "",
    })),
  };
}

export function CandidateProfileForm({
  initialProfile,
  disabled = false,
}: {
  initialProfile: CandidateProfile;
  disabled?: boolean;
}) {
  const [profile, setProfile] = useState(initialProfile);
  const [avatarAction, setAvatarAction] = useState<UploadAction>({
    kind: "none",
  });
  const [resumeAction, setResumeAction] = useState<UploadAction>({
    kind: "none",
  });
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  const [confirmAvatarOpen, setConfirmAvatarOpen] = useState(false);
  const [confirmResumeOpen, setConfirmResumeOpen] = useState(false);

  const form = useForm({
    defaultValues: toFormValues(initialProfile),
    validators: {
      onChange: candidateProfileSchema,
      onSubmit: candidateProfileSchema,
    },
    onSubmit: async ({ value }) => {
      setServerErrors({});
      setSaved(false);

      const payload: Record<string, unknown> = {
        headline: value.headline.trim(),
        bio: value.bio.trim(),
        skills: value.skills,
        experience: value.experience.map((entry) => ({
          company: entry.company.trim(),
          title: entry.title.trim(),
          start_date: entry.start_date.trim(),
          end_date: entry.current
            ? null
            : entry.end_date
              ? entry.end_date.trim()
              : null,
          current: entry.current,
          description: entry.description.trim(),
        })),
        links: value.links.map((link) => ({
          label: link.label.trim(),
          url: link.url.trim(),
        })),
      };
      if (avatarAction.kind === "upload") {
        payload.avatar_upload_id = avatarAction.id;
      } else if (avatarAction.kind === "remove") {
        payload.avatar_upload_id = null;
      }
      if (resumeAction.kind === "upload") {
        payload.resume_upload_id = resumeAction.id;
      } else if (resumeAction.kind === "remove") {
        payload.resume_upload_id = null;
      }

      try {
        const updated = await apiClient<CandidateProfile>("/candidates/me", {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        setProfile(updated);
        setAvatarAction({ kind: "none" });
        setResumeAction({ kind: "none" });
        form.reset(toFormValues(updated));
        setSaved(true);
        toast.success("Profile updated.");
      } catch (error) {
        if (error instanceof ApiError) {
          setServerErrors(mapApiErrors(error));
          toast.error(error.message);
        } else {
          toast.error("Could not update your profile. Please try again.");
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

  const currentAvatarUrl =
    avatarAction.kind === "remove" ? null : (profile.avatar?.url ?? null);
  const currentResume = profile.resume;
  const pendingAvatarId =
    avatarAction.kind === "upload" ? avatarAction.id : null;
  const pendingResumeId =
    resumeAction.kind === "upload" ? resumeAction.id : null;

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
          <CardTitle>Candidate profile</CardTitle>
          <CardDescription>
            Introduce yourself to recruiters. Your headline, bio, skills,
            experience and links appear on your candidate profile.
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
              <p>Profile updated.</p>
            </div>
          ) : null}

          <div className="space-y-2">
            <Label>Profile photo</Label>
            <FileUpload
              purpose="candidate_avatar"
              accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
              maxBytes={MAX_IMAGE_BYTES}
              mode="image"
              disabled={disabled}
              currentUrl={currentAvatarUrl}
              pendingUploadId={pendingAvatarId}
              description="JPG, PNG or WebP up to 2 MB."
              onUploaded={(uploadId) => {
                setAvatarAction({ kind: "upload", id: uploadId });
                clearServerError("avatar_upload_id");
                setSaved(false);
              }}
              onClearPending={() => setAvatarAction({ kind: "none" })}
            />
            {!disabled && profile.avatar && avatarAction.kind === "none" ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="text-destructive hover:text-destructive"
                onClick={() => setConfirmAvatarOpen(true)}
              >
                <X className="size-4" aria-hidden="true" />
                Remove current photo
              </Button>
            ) : null}
            {avatarAction.kind === "remove" ? (
              <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                <span>Your photo will be removed when you save.</span>
                <Button
                  type="button"
                  variant="link"
                  size="sm"
                  className="h-auto p-0"
                  onClick={() => setAvatarAction({ kind: "none" })}
                >
                  Undo
                </Button>
              </div>
            ) : null}
            {serverErrors.avatar_upload_id ? (
              <p role="alert" className="text-sm text-destructive">
                {serverErrors.avatar_upload_id}
              </p>
            ) : null}
          </div>

          <form.Field name="headline">
            {(field) => {
              const error =
                serverErrors.headline ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="candidate-headline">Headline</Label>
                  <Input
                    id="candidate-headline"
                    placeholder="e.g. Backend developer focused on Python and Django"
                    maxLength={160}
                    disabled={disabled}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      clearServerError("headline");
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error ? "candidate-headline-error" : undefined
                    }
                  />
                  <div className="flex justify-between gap-2">
                    <div>
                      {error ? (
                        <p
                          id="candidate-headline-error"
                          className="text-sm text-destructive"
                        >
                          {error}
                        </p>
                      ) : null}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {field.state.value.length}/160
                    </p>
                  </div>
                </div>
              );
            }}
          </form.Field>

          <form.Field name="bio">
            {(field) => {
              const error =
                serverErrors.bio ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="candidate-bio">Bio</Label>
                  <Textarea
                    id="candidate-bio"
                    rows={5}
                    maxLength={2000}
                    placeholder="Tell recruiters about your background, interests and what you are looking for."
                    disabled={disabled}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value);
                      clearServerError("bio");
                      setSaved(false);
                    }}
                    onBlur={field.handleBlur}
                    aria-invalid={Boolean(error)}
                    aria-describedby={error ? "candidate-bio-error" : undefined}
                  />
                  <div className="flex justify-between gap-2">
                    <div>
                      {error ? (
                        <p
                          id="candidate-bio-error"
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

          <form.Field name="skills">
            {(field) => {
              const error =
                serverErrors.skills ||
                firstValidationError(field.state.meta.errors);
              return (
                <div className="space-y-1.5">
                  <Label htmlFor="candidate-skills">Skills</Label>
                  <TagInput
                    id="candidate-skills"
                    value={field.state.value}
                    onChange={(next) => {
                      field.handleChange(next);
                      clearServerError("skills");
                      setSaved(false);
                    }}
                    maxItems={MAX_SKILLS}
                    maxLength={50}
                    disabled={disabled}
                    placeholder="Add a skill, e.g. Python"
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error ? "candidate-skills-error" : undefined
                    }
                  />
                  {error ? (
                    <p
                      id="candidate-skills-error"
                      role="alert"
                      className="text-sm text-destructive"
                    >
                      {error}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>

          <form.Field name="experience" mode="array">
            {(experienceField) => {
              const entries = experienceField.state.value;
              const arrayError =
                serverErrors.experience ||
                firstValidationError(experienceField.state.meta.errors);
              return (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <Label>Experience</Label>
                      <p className="text-xs text-muted-foreground">
                        Up to {MAX_EXPERIENCE} roles. Dates use year and month.
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={disabled || entries.length >= MAX_EXPERIENCE}
                      onClick={() =>
                        experienceField.pushValue({ ...EMPTY_EXPERIENCE })
                      }
                    >
                      <Plus className="size-4" aria-hidden="true" />
                      Add role
                    </Button>
                  </div>

                  {entries.length === 0 ? (
                    <p className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
                      No experience added yet.
                    </p>
                  ) : null}

                  {entries.map((_, index) => (
                    <div
                      key={index}
                      className="space-y-4 rounded-lg border bg-muted/20 p-4"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-medium">Role {index + 1}</p>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          disabled={disabled}
                          onClick={() => {
                            experienceField.removeValue(index);
                            clearServerError("experience");
                            setSaved(false);
                          }}
                        >
                          <Trash2 className="size-4" aria-hidden="true" />
                          Remove
                        </Button>
                      </div>

                      <div className="grid gap-4 sm:grid-cols-2">
                        <form.Field name={`experience[${index}].company`}>
                          {(field) => {
                            const error = firstValidationError(
                              field.state.meta.errors
                            );
                            return (
                              <div className="space-y-1.5">
                                <Label
                                  htmlFor={`experience-${index}-company`}
                                >
                                  Company
                                </Label>
                                <Input
                                  id={`experience-${index}-company`}
                                  maxLength={120}
                                  disabled={disabled}
                                  value={field.state.value}
                                  onChange={(event) => {
                                    field.handleChange(event.target.value);
                                    clearServerError("experience");
                                    setSaved(false);
                                  }}
                                  onBlur={field.handleBlur}
                                  aria-invalid={Boolean(error)}
                                />
                                {error ? (
                                  <p className="text-sm text-destructive">
                                    {error}
                                  </p>
                                ) : null}
                              </div>
                            );
                          }}
                        </form.Field>

                        <form.Field name={`experience[${index}].title`}>
                          {(field) => {
                            const error = firstValidationError(
                              field.state.meta.errors
                            );
                            return (
                              <div className="space-y-1.5">
                                <Label htmlFor={`experience-${index}-title`}>
                                  Title
                                </Label>
                                <Input
                                  id={`experience-${index}-title`}
                                  maxLength={120}
                                  disabled={disabled}
                                  value={field.state.value}
                                  onChange={(event) => {
                                    field.handleChange(event.target.value);
                                    clearServerError("experience");
                                    setSaved(false);
                                  }}
                                  onBlur={field.handleBlur}
                                  aria-invalid={Boolean(error)}
                                />
                                {error ? (
                                  <p className="text-sm text-destructive">
                                    {error}
                                  </p>
                                ) : null}
                              </div>
                            );
                          }}
                        </form.Field>

                        <form.Field name={`experience[${index}].start_date`}>
                          {(field) => {
                            const error = firstValidationError(
                              field.state.meta.errors
                            );
                            return (
                              <div className="space-y-1.5">
                                <Label
                                  htmlFor={`experience-${index}-start-date`}
                                >
                                  Start date
                                </Label>
                                <Input
                                  id={`experience-${index}-start-date`}
                                  type="month"
                                  disabled={disabled}
                                  value={field.state.value}
                                  onChange={(event) => {
                                    field.handleChange(event.target.value);
                                    clearServerError("experience");
                                    setSaved(false);
                                  }}
                                  onBlur={field.handleBlur}
                                  aria-invalid={Boolean(error)}
                                />
                                {error ? (
                                  <p className="text-sm text-destructive">
                                    {error}
                                  </p>
                                ) : null}
                              </div>
                            );
                          }}
                        </form.Field>

                        <form.Field name={`experience[${index}].end_date`}>
                          {(field) => {
                            const error = firstValidationError(
                              field.state.meta.errors
                            );
                            return (
                              <div className="space-y-1.5">
                                <Label
                                  htmlFor={`experience-${index}-end-date`}
                                >
                                  End date
                                </Label>
                                <Input
                                  id={`experience-${index}-end-date`}
                                  type="month"
                                  disabled={
                                    disabled ||
                                    Boolean(
                                      entries[index]?.current
                                    )
                                  }
                                  value={field.state.value ?? ""}
                                  onChange={(event) => {
                                    field.handleChange(event.target.value);
                                    clearServerError("experience");
                                    setSaved(false);
                                  }}
                                  onBlur={field.handleBlur}
                                  aria-invalid={Boolean(error)}
                                />
                                {error ? (
                                  <p className="text-sm text-destructive">
                                    {error}
                                  </p>
                                ) : null}
                              </div>
                            );
                          }}
                        </form.Field>

                        <form.Field name={`experience[${index}].current`}>
                          {(field) => (
                            <div className="flex items-center gap-2 sm:col-span-2">
                              <input
                                id={`experience-${index}-current`}
                                type="checkbox"
                                className="size-4 rounded border-input"
                                disabled={disabled}
                                checked={field.state.value}
                                onChange={(event) => {
                                  const checked = event.target.checked;
                                  field.handleChange(checked);
                                  if (checked) {
                                    form.setFieldValue(
                                      `experience[${index}].end_date`,
                                      ""
                                    );
                                  }
                                  clearServerError("experience");
                                  setSaved(false);
                                }}
                              />
                              <Label
                                htmlFor={`experience-${index}-current`}
                                className="font-normal"
                              >
                                I currently work here
                              </Label>
                            </div>
                          )}
                        </form.Field>

                        <form.Field name={`experience[${index}].description`}>
                          {(field) => {
                            const error = firstValidationError(
                              field.state.meta.errors
                            );
                            return (
                              <div className="space-y-1.5 sm:col-span-2">
                                <Label
                                  htmlFor={`experience-${index}-description`}
                                >
                                  Description
                                </Label>
                                <Textarea
                                  id={`experience-${index}-description`}
                                  rows={3}
                                  maxLength={1000}
                                  disabled={disabled}
                                  value={field.state.value}
                                  onChange={(event) => {
                                    field.handleChange(event.target.value);
                                    clearServerError("experience");
                                    setSaved(false);
                                  }}
                                  onBlur={field.handleBlur}
                                  aria-invalid={Boolean(error)}
                                />
                                {error ? (
                                  <p className="text-sm text-destructive">
                                    {error}
                                  </p>
                                ) : null}
                              </div>
                            );
                          }}
                        </form.Field>
                      </div>
                    </div>
                  ))}

                  {arrayError ? (
                    <p role="alert" className="text-sm text-destructive">
                      {arrayError}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>

          <form.Field name="links" mode="array">
            {(linksField) => {
              const entries = linksField.state.value;
              const arrayError =
                serverErrors.links ||
                firstValidationError(linksField.state.meta.errors);
              return (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <Label>Links</Label>
                      <p className="text-xs text-muted-foreground">
                        GitHub, portfolio or LinkedIn. Up to {MAX_LINKS} links.
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={disabled || entries.length >= MAX_LINKS}
                      onClick={() => linksField.pushValue({ ...EMPTY_LINK })}
                    >
                      <Plus className="size-4" aria-hidden="true" />
                      Add link
                    </Button>
                  </div>

                  {entries.length === 0 ? (
                    <p className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
                      No links added yet.
                    </p>
                  ) : null}

                  {entries.map((_, index) => (
                    <div
                      key={index}
                      className="grid gap-3 rounded-lg border bg-muted/20 p-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)_auto] sm:items-start"
                    >
                      <form.Field name={`links[${index}].label`}>
                        {(field) => {
                          const error = firstValidationError(
                            field.state.meta.errors
                          );
                          return (
                            <div className="space-y-1.5">
                              <Label htmlFor={`link-${index}-label`}>
                                Label
                              </Label>
                              <Input
                                id={`link-${index}-label`}
                                placeholder="GitHub"
                                maxLength={50}
                                disabled={disabled}
                                value={field.state.value}
                                onChange={(event) => {
                                  field.handleChange(event.target.value);
                                  clearServerError("links");
                                  setSaved(false);
                                }}
                                onBlur={field.handleBlur}
                                aria-invalid={Boolean(error)}
                              />
                              {error ? (
                                <p className="text-sm text-destructive">
                                  {error}
                                </p>
                              ) : null}
                            </div>
                          );
                        }}
                      </form.Field>

                      <form.Field name={`links[${index}].url`}>
                        {(field) => {
                          const error = firstValidationError(
                            field.state.meta.errors
                          );
                          return (
                            <div className="space-y-1.5">
                              <Label htmlFor={`link-${index}-url`}>URL</Label>
                              <Input
                                id={`link-${index}-url`}
                                type="url"
                                placeholder="https://github.com/username"
                                maxLength={500}
                                disabled={disabled}
                                value={field.state.value}
                                onChange={(event) => {
                                  field.handleChange(event.target.value);
                                  clearServerError("links");
                                  setSaved(false);
                                }}
                                onBlur={field.handleBlur}
                                aria-invalid={Boolean(error)}
                              />
                              {error ? (
                                <p className="text-sm text-destructive">
                                  {error}
                                </p>
                              ) : null}
                            </div>
                          );
                        }}
                      </form.Field>

                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="sm:mt-6"
                        aria-label={`Remove link ${index + 1}`}
                        disabled={disabled}
                        onClick={() => {
                          linksField.removeValue(index);
                          clearServerError("links");
                          setSaved(false);
                        }}
                      >
                        <Trash2 className="size-4" aria-hidden="true" />
                      </Button>
                    </div>
                  ))}

                  {arrayError ? (
                    <p role="alert" className="text-sm text-destructive">
                      {arrayError}
                    </p>
                  ) : null}
                </div>
              );
            }}
          </form.Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Resume</CardTitle>
          <CardDescription>
            Upload a PDF resume up to 5 MB. Resumes are private and shared only
            through short-lived signed links.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {currentResume ? (
            <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-muted/30 p-3">
              <FileText
                className="size-5 shrink-0 text-muted-foreground"
                aria-hidden="true"
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">
                  {currentResume.filename}
                </p>
                <p className="text-xs text-muted-foreground">
                  {formatBytes(currentResume.bytes)} · Uploaded{" "}
                  {currentResume.uploaded_at.slice(0, 10)}
                </p>
              </div>
              <Button asChild variant="outline" size="sm">
                <a
                  href={currentResume.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  download={currentResume.filename}
                >
                  <Download className="size-4" aria-hidden="true" />
                  Download
                </a>
              </Button>
              {!disabled && resumeAction.kind === "none" ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="text-destructive hover:text-destructive"
                  onClick={() => setConfirmResumeOpen(true)}
                >
                  <X className="size-4" aria-hidden="true" />
                  Remove
                </Button>
              ) : null}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              No resume uploaded yet.
            </p>
          )}

          {currentResume && resumeAction.kind !== "remove" ? (
            <p className="text-xs text-muted-foreground">
              The download link is signed and expires shortly. Reload the page
              to generate a fresh link.
            </p>
          ) : null}

          {resumeAction.kind === "remove" ? (
            <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
              <span>Your resume will be removed when you save.</span>
              <Button
                type="button"
                variant="link"
                size="sm"
                className="h-auto p-0"
                onClick={() => setResumeAction({ kind: "none" })}
              >
                Undo
              </Button>
            </div>
          ) : null}

          <FileUpload
            purpose="candidate_resume"
            accept="application/pdf,.pdf"
            maxBytes={MAX_PDF_BYTES}
            mode="file"
            disabled={disabled}
            currentLabel={currentResume?.filename}
            pendingUploadId={pendingResumeId}
            description="PDF only, up to 5 MB."
            onUploaded={(uploadId) => {
              setResumeAction({ kind: "upload", id: uploadId });
              clearServerError("resume_upload_id");
              setSaved(false);
            }}
            onClearPending={() => setResumeAction({ kind: "none" })}
          />
          {serverErrors.resume_upload_id ? (
            <p role="alert" className="text-sm text-destructive">
              {serverErrors.resume_upload_id}
            </p>
          ) : null}
          {serverErrors.non_field_errors ? (
            <p role="alert" className="text-sm text-destructive">
              {serverErrors.non_field_errors}
            </p>
          ) : null}
        </CardContent>
      </Card>

      {!disabled ? (
        <div className="flex items-center justify-end gap-3">
          <form.Subscribe
            selector={(state) => [state.canSubmit, state.isSubmitting] as const}
          >
            {([canSubmit, isSubmitting]) => (
              <Button type="submit" disabled={!canSubmit || isSubmitting}>
                {isSubmitting ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                ) : null}
                {isSubmitting ? "Saving profile..." : "Save profile"}
              </Button>
            )}
          </form.Subscribe>
        </div>
      ) : null}

      <ConfirmDialog
        open={confirmAvatarOpen}
        onOpenChange={setConfirmAvatarOpen}
        title="Remove profile photo?"
        description="Your current photo will be deleted after you save changes. You can upload a new photo at any time."
        confirmLabel="Remove photo"
        variant="destructive"
        onConfirm={() => {
          setAvatarAction({ kind: "remove" });
          setConfirmAvatarOpen(false);
          setSaved(false);
        }}
      />

      <ConfirmDialog
        open={confirmResumeOpen}
        onOpenChange={setConfirmResumeOpen}
        title="Remove resume?"
        description="Your resume will be deleted after you save changes. You can upload a new resume at any time."
        confirmLabel="Remove resume"
        variant="destructive"
        onConfirm={() => {
          setResumeAction({ kind: "remove" });
          setConfirmResumeOpen(false);
          setSaved(false);
        }}
      />
    </form>
  );
}
