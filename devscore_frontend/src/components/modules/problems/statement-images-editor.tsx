"use client";

import { Plus, Trash2 } from "lucide-react";
import Image from "next/image";

import { FileUpload } from "@/components/shared/file-upload";
import { Button } from "@/components/ui/button";
import { MAX_IMAGE_BYTES } from "@/types/profile";
import { MAX_STATEMENT_IMAGES } from "@/types/problem";

export interface ImageUploadSlot {
  key: string;
  uploadId: string | null;
}

interface StatementImagesEditorProps {
  existingUrls: string[];
  slots: ImageUploadSlot[];
  clearExisting: boolean;
  disabled?: boolean;
  error?: string | null;
  onAddSlot: () => void;
  onSlotUploaded: (key: string, uploadId: string) => void;
  onSlotCleared: (key: string) => void;
  onRemoveSlot: (key: string) => void;
  onClearExistingChange: (clear: boolean) => void;
}

export function StatementImagesEditor({
  existingUrls,
  slots,
  clearExisting,
  disabled = false,
  error,
  onAddSlot,
  onSlotUploaded,
  onSlotCleared,
  onRemoveSlot,
  onClearExistingChange,
}: StatementImagesEditorProps) {
  return (
    <div className="space-y-4">
      {existingUrls.length > 0 && !clearExisting ? (
        <div className="space-y-2">
          <p className="text-sm font-medium">Current statement images</p>
          <div className="flex flex-wrap gap-3">
            {existingUrls.map((url, index) => (
              <div
                key={`${url}-${index}`}
                className="overflow-hidden rounded-lg border bg-muted"
              >
                <Image
                  src={url}
                  alt={`Statement image ${index + 1}`}
                  width={160}
                  height={112}
                  unoptimized
                  className="h-28 w-40 object-cover"
                />
              </div>
            ))}
          </div>
          {!disabled ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="text-destructive hover:text-destructive"
              onClick={() => onClearExistingChange(true)}
            >
              <Trash2 className="size-4" aria-hidden="true" />
              Remove current images
            </Button>
          ) : null}
        </div>
      ) : null}

      {clearExisting && existingUrls.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <span>Current images will be removed when you save.</span>
          {!disabled ? (
            <Button
              type="button"
              variant="link"
              size="sm"
              className="h-auto p-0"
              onClick={() => onClearExistingChange(false)}
            >
              Undo
            </Button>
          ) : null}
        </div>
      ) : null}

      {slots.length > 0 ? (
        <div className="space-y-3">
          {slots.map((slot, index) => (
            <div key={slot.key} className="space-y-2 rounded-lg border p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-medium">New image {index + 1}</p>
                {!disabled ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="text-destructive hover:text-destructive"
                    onClick={() => onRemoveSlot(slot.key)}
                  >
                    <Trash2 className="size-4" aria-hidden="true" />
                    Remove
                  </Button>
                ) : null}
              </div>
              <FileUpload
                purpose="problem_image"
                accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                maxBytes={MAX_IMAGE_BYTES}
                mode="image"
                disabled={disabled}
                pendingUploadId={slot.uploadId}
                description="JPG, PNG or WebP up to 2 MB."
                onUploaded={(uploadId) => onSlotUploaded(slot.key, uploadId)}
                onClearPending={() => onSlotCleared(slot.key)}
              />
            </div>
          ))}
        </div>
      ) : null}

      {!disabled ? (
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={slots.length >= MAX_STATEMENT_IMAGES}
          onClick={onAddSlot}
        >
          <Plus className="size-4" aria-hidden="true" />
          Add image
        </Button>
      ) : null}

      <p className="text-xs text-muted-foreground">
        JPG, PNG or WebP up to 2 MB each, up to {MAX_STATEMENT_IMAGES} statement
        images.
        {existingUrls.length > 0
          ? " Uploading new images replaces the current set when you save."
          : ""}{" "}
        Wait for uploads to finish before saving.
      </p>

      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
