"use client";

import { FileText, ImageIcon, Loader2, RotateCcw, Upload, X } from "lucide-react";
import Image from "next/image";
import { useEffect, useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/apiClient";
import { ApiError } from "@/lib/errors";
import { cn } from "@/lib/utils";
import type { UploadPurpose, UploadSignature } from "@/types/profile";

type UploadStatus = "idle" | "signing" | "uploading" | "uploaded" | "error";

interface FileUploadProps {
  purpose: UploadPurpose;
  /** Comma-separated MIME types accepted by the input and client validation. */
  accept: string;
  maxBytes: number;
  disabled?: boolean;
  mode?: "image" | "file";
  currentUrl?: string | null;
  currentLabel?: string;
  pendingUploadId?: string | null;
  description?: string;
  onUploaded: (uploadId: string, file: File) => void;
  onClearPending?: () => void;
  className?: string;
}

const EXTENSION_MIME: Record<string, string> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
  pdf: "application/pdf",
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function extensionOf(filename: string): string {
  return filename.includes(".")
    ? filename.split(".").pop()?.toLowerCase() ?? ""
    : "";
}

function matchesAccept(file: File, accept: string): boolean {
  const accepted = accept
    .split(",")
    .map((item) => item.trim().toLowerCase())
    .filter(Boolean);
  const mime = file.type.toLowerCase();
  if (mime) {
    return accepted.some((item) => {
      if (item.endsWith("/*")) {
        return mime.startsWith(item.slice(0, -1));
      }
      return item === mime;
    });
  }
  return accepted.includes(EXTENSION_MIME[extensionOf(file.name)] ?? "");
}

function resolveContentType(file: File): string {
  if (file.type) {
    return file.type.toLowerCase();
  }
  return EXTENSION_MIME[extensionOf(file.name)] ?? "application/octet-stream";
}

function extractCloudinaryError(responseText: string): string | null {
  try {
    const payload = JSON.parse(responseText) as { error?: { message?: unknown } };
    if (payload.error && typeof payload.error.message === "string") {
      return payload.error.message;
    }
  } catch {
    // Fall through to a generic message.
  }
  return null;
}

export function FileUpload({
  purpose,
  accept,
  maxBytes,
  disabled = false,
  mode = "file",
  currentUrl,
  currentLabel,
  pendingUploadId,
  description,
  onUploaded,
  onClearPending,
  className,
}: FileUploadProps) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const xhrRef = useRef<XMLHttpRequest | null>(null);
  const cancelledRef = useRef(false);
  const previousPendingRef = useRef<string | null | undefined>(pendingUploadId);

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [status, setStatus] = useState<UploadStatus>("idle");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const isBusy = status === "signing" || status === "uploading";
  const isBusyRef = useRef(isBusy);
  const isUploaded = Boolean(pendingUploadId) && !isBusy && status !== "error";

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  useEffect(() => {
    return () => {
      xhrRef.current?.abort();
      xhrRef.current = null;
    };
  }, []);

  useEffect(() => {
    isBusyRef.current = isBusy;
  }, [isBusy]);

  useEffect(() => {
    if (
      previousPendingRef.current &&
      !pendingUploadId &&
      !isBusyRef.current
    ) {
      setFile(null);
      setPreviewUrl(null);
      setStatus("idle");
      setProgress(0);
      setError(null);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
    previousPendingRef.current = pendingUploadId;
  }, [pendingUploadId]);

  function clearSelection() {
    cancelledRef.current = true;
    xhrRef.current?.abort();
    xhrRef.current = null;
    onClearPending?.();
    setFile(null);
    setPreviewUrl(null);
    setStatus("idle");
    setProgress(0);
    setError(null);
    if (inputRef.current) {
      inputRef.current.value = "";
    }
  }

  function cancelUpload() {
    cancelledRef.current = true;
    xhrRef.current?.abort();
    xhrRef.current = null;
    setProgress(0);
    setStatus("idle");
    setError("Upload cancelled. You can retry or choose another file.");
  }

  async function uploadToCloudinary(
    signature: UploadSignature,
    selected: File
  ): Promise<void> {
    await new Promise<void>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhrRef.current = xhr;
      xhr.open("POST", signature.upload_url, true);
      xhr.withCredentials = false;

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          setProgress(Math.round((event.loaded / event.total) * 100));
        }
      };

      xhr.onload = () => {
        xhrRef.current = null;
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve();
          return;
        }
        reject(
          new Error(
            extractCloudinaryError(xhr.responseText) ??
              "The file storage service rejected the upload. Please try again."
          )
        );
      };
      xhr.onerror = () => {
        xhrRef.current = null;
        reject(
          new Error(
            "Could not reach the file storage service. Check your connection and try again."
          )
        );
      };
      xhr.onabort = () => {
        xhrRef.current = null;
        reject(new DOMException("Upload aborted.", "AbortError"));
      };

      const formData = new FormData();
      for (const [key, value] of Object.entries(signature.fields)) {
        formData.append(key, value);
      }
      formData.append("file", selected);
      xhr.send(formData);
    });
  }

  async function startUpload(selected: File) {
    cancelledRef.current = false;
    setError(null);
    setProgress(0);
    setStatus("signing");

    try {
      const signature = await apiClient<UploadSignature>("/uploads/signature", {
        method: "POST",
        body: JSON.stringify({
          purpose,
          filename: selected.name,
          content_type: resolveContentType(selected),
          size_bytes: selected.size,
        }),
      });
      if (cancelledRef.current) {
        return;
      }
      setStatus("uploading");
      await uploadToCloudinary(signature, selected);
      if (cancelledRef.current) {
        return;
      }
      setProgress(100);
      setStatus("uploaded");
      onUploaded(signature.upload_id, selected);
    } catch (uploadError) {
      if (
        cancelledRef.current ||
        (uploadError instanceof DOMException && uploadError.name === "AbortError")
      ) {
        setProgress(0);
        setStatus("idle");
        return;
      }
      const message =
        uploadError instanceof ApiError
          ? uploadError.message
          : uploadError instanceof Error
            ? uploadError.message
            : "Upload failed. Please try again.";
      setProgress(0);
      setStatus("error");
      setError(message);
    }
  }

  function validateAndUpload(selected: File) {
    if (!matchesAccept(selected, accept)) {
      setFile(null);
      setPreviewUrl(null);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
      setStatus("error");
      setError("This file type is not allowed.");
      return;
    }
    if (selected.size <= 0) {
      setFile(null);
      setPreviewUrl(null);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
      setStatus("error");
      setError("The selected file is empty.");
      return;
    }
    if (selected.size > maxBytes) {
      setFile(null);
      setPreviewUrl(null);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
      setStatus("error");
      setError(
        `File is too large. The maximum size is ${formatBytes(maxBytes)}.`
      );
      return;
    }

    if (pendingUploadId) {
      onClearPending?.();
    }
    cancelledRef.current = false;
    setFile(selected);
    setPreviewUrl(mode === "image" ? URL.createObjectURL(selected) : null);
    void startUpload(selected);
  }

  const displayUrl = previewUrl ?? currentUrl ?? null;
  const showUploadedState = isUploaded || status === "uploaded";
  const chosenFile = file;

  return (
    <div className={cn("space-y-3", className)}>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept={accept}
        className="sr-only"
        disabled={disabled || isBusy}
        onChange={(event) => {
          const selected = event.target.files?.[0];
          if (selected) {
            validateAndUpload(selected);
          }
        }}
      />

      {mode === "image" ? (
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex size-24 shrink-0 items-center justify-center overflow-hidden rounded-full border bg-muted">
            {displayUrl ? (
              <Image
                src={displayUrl}
                alt="Current image preview"
                width={96}
                height={96}
                unoptimized={displayUrl.startsWith("blob:")}
                className="size-24 object-cover"
              />
            ) : (
              <ImageIcon className="size-8 text-muted-foreground" aria-hidden="true" />
            )}
          </div>
          <div className="space-y-2">
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={disabled || isBusy}
                onClick={() => inputRef.current?.click()}
              >
                {isBusy ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Upload className="size-4" aria-hidden="true" />
                )}
                {displayUrl ? "Change image" : "Choose image"}
              </Button>
              {showUploadedState || (chosenFile && !disabled) ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={disabled || isBusy}
                  onClick={clearSelection}
                >
                  <X className="size-4" aria-hidden="true" />
                  {showUploadedState ? "Clear selection" : "Remove"}
                </Button>
              ) : null}
            </div>
            {description ? (
              <p className="text-xs text-muted-foreground">{description}</p>
            ) : null}
          </div>
        </div>
      ) : (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={disabled || isBusy}
              onClick={() => inputRef.current?.click()}
            >
              {isBusy ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Upload className="size-4" aria-hidden="true" />
              )}
              {chosenFile || currentLabel ? "Choose a different file" : "Choose file"}
            </Button>
            {(chosenFile || showUploadedState) && !disabled ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={isBusy}
                onClick={clearSelection}
              >
                <X className="size-4" aria-hidden="true" />
                Clear
              </Button>
            ) : null}
          </div>
          {description ? (
            <p className="text-xs text-muted-foreground">{description}</p>
          ) : null}
          {chosenFile ? (
            <div className="flex items-center gap-3 rounded-lg border bg-muted/40 p-3">
              <FileText className="size-5 shrink-0 text-muted-foreground" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{chosenFile.name}</p>
                <p className="text-xs text-muted-foreground">
                  {formatBytes(chosenFile.size)}
                </p>
              </div>
            </div>
          ) : null}
        </div>
      )}

      {isBusy ? (
        <div className="space-y-1.5" role="status" aria-live="polite">
          <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>
              {status === "signing"
                ? "Preparing upload..."
                : `Uploading... ${progress}%`}
            </span>
            {status === "uploading" ? (
              <button
                type="button"
                className="font-medium text-foreground underline-offset-4 hover:underline"
                onClick={cancelUpload}
              >
                Cancel
              </button>
            ) : null}
          </div>
          <div
            role="progressbar"
            aria-label="Upload progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={progress}
            className="h-2 w-full overflow-hidden rounded-full bg-muted"
          >
            <div
              className="h-full rounded-full bg-primary transition-[width]"
              style={{ width: `${status === "signing" ? 0 : progress}%` }}
            />
          </div>
        </div>
      ) : null}

      {showUploadedState && !isBusy ? (
        <p role="status" className="text-sm font-medium text-success">
          Upload complete. Save your changes to apply it.
        </p>
      ) : null}

      {error && !isBusy ? (
        <div role="alert" className="space-y-2 text-sm text-destructive">
          <p>{error}</p>
          {chosenFile && status === "error" ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={disabled}
              onClick={() => void startUpload(chosenFile)}
            >
              <RotateCcw className="size-4" aria-hidden="true" />
              Retry upload
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
