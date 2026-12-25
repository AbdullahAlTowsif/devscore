"use client";

import { X } from "lucide-react";
import { useState, type KeyboardEvent } from "react";

import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

interface TagInputProps {
  id: string;
  value: string[];
  onChange: (value: string[]) => void;
  maxItems?: number;
  maxLength?: number;
  disabled?: boolean;
  placeholder?: string;
  suggestions?: string[];
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
  className?: string;
}

export function TagInput({
  id,
  value,
  onChange,
  maxItems = 30,
  maxLength = 50,
  disabled = false,
  placeholder = "Type a skill and press Enter or comma",
  suggestions,
  "aria-describedby": ariaDescribedBy,
  "aria-invalid": ariaInvalid,
  className,
}: TagInputProps) {
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);

  function addTag(rawValue: string) {
    const candidates = rawValue
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

    if (candidates.length === 0) {
      setDraft("");
      return;
    }

    let next = [...value];
    let message: string | null = null;
    for (const candidate of candidates) {
      if (candidate.length > maxLength) {
        message = `Each item must be ${maxLength} characters or fewer.`;
        continue;
      }
      if (
        next.some(
          (existing) => existing.toLowerCase() === candidate.toLowerCase()
        )
      ) {
        continue;
      }
      if (next.length >= maxItems) {
        message = `You can add up to ${maxItems} items.`;
        break;
      }
      next = [...next, candidate];
    }

    if (next.length !== value.length) {
      onChange(next);
    }
    setError(message);
    setDraft("");
  }

  function removeTag(index: number) {
    if (disabled) {
      return;
    }
    onChange(value.filter((_, itemIndex) => itemIndex !== index));
    setError(null);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addTag(draft);
      return;
    }
    if (event.key === "Backspace" && draft === "" && value.length > 0) {
      event.preventDefault();
      removeTag(value.length - 1);
    }
  }

  const availableSuggestions = (suggestions ?? [])
    .filter(
      (suggestion) =>
        !value.some(
          (existing) => existing.toLowerCase() === suggestion.toLowerCase()
        )
    )
    .filter(
      (suggestion) =>
        draft.trim() === "" ||
        suggestion.toLowerCase().includes(draft.trim().toLowerCase())
    )
    .slice(0, 8);

  return (
    <div className={cn("space-y-2", className)}>
      <div
        className={cn(
          "flex min-h-9 w-full flex-wrap items-center gap-1.5 rounded-md border border-input bg-transparent px-2 py-1.5 shadow-sm focus-within:ring-2 focus-within:ring-ring",
          disabled && "cursor-not-allowed opacity-50"
        )}
      >
        {value.map((tag, index) => (
          <span
            key={`${tag}-${index}`}
            className="inline-flex items-center gap-1 rounded-md bg-secondary px-2 py-0.5 text-xs font-medium text-secondary-foreground"
          >
            {tag}
            {!disabled ? (
              <button
                type="button"
                className="rounded-sm text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                aria-label={`Remove ${tag}`}
                onClick={() => removeTag(index)}
              >
                <X className="size-3" aria-hidden="true" />
              </button>
            ) : null}
          </span>
        ))}
        <Input
          id={id}
          value={draft}
          disabled={disabled}
          placeholder={value.length === 0 ? placeholder : "Add another..."}
          className="h-6 min-w-32 flex-1 border-0 bg-transparent px-1 py-0 shadow-none focus-visible:ring-0"
          onChange={(event) => {
            setDraft(event.target.value);
            if (error) {
              setError(null);
            }
          }}
          onKeyDown={handleKeyDown}
          onBlur={() => {
            if (draft.trim()) {
              addTag(draft);
            }
          }}
          aria-describedby={ariaDescribedBy}
          aria-invalid={ariaInvalid}
        />
      </div>
      {availableSuggestions.length > 0 && !disabled ? (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-muted-foreground">Suggestions:</span>
          {availableSuggestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              className="rounded-md border px-2 py-0.5 text-xs font-medium transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              onClick={() => addTag(suggestion)}
            >
              {suggestion}
            </button>
          ))}
        </div>
      ) : null}
      <p className="text-xs text-muted-foreground">
        Press Enter or comma to add. Up to {maxItems} items.
      </p>
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
