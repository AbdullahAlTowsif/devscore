"use client";

import { AlertTriangle, Loader2, Save, Send } from "lucide-react";

import { PublishIssuesList } from "@/components/modules/assessments/review-step";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface PublishStepProps {
  issues: string[];
  serverIssues: string[];
  isDemo: boolean;
  isSaving: boolean;
  isPublishing: boolean;
  onSaveDraft: () => void;
  onPublish: () => void;
}

export function PublishStep({
  issues,
  serverIssues,
  isDemo,
  isSaving,
  isPublishing,
  onSaveDraft,
  onPublish,
}: PublishStepProps) {
  const busy = isSaving || isPublishing;
  const publishDisabled = isDemo || busy || issues.length > 0;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Publish assessment</CardTitle>
          <CardDescription>
            Save the assessment as a draft to keep editing later, or publish it
            to lock the content and capture a snapshot of every question.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {serverIssues.length > 0 ? (
            <div
              role="alert"
              className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm"
            >
              <div className="flex items-start gap-2">
                <AlertTriangle
                  className="mt-0.5 size-4 shrink-0 text-destructive"
                  aria-hidden="true"
                />
                <div className="space-y-1">
                  <p className="font-medium">
                    Publishing failed — fix these issues:
                  </p>
                  <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
                    {serverIssues.map((issue, index) => (
                      <li key={`${index}-${issue}`}>{issue}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          ) : null}

          <PublishIssuesList issues={issues} />

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-end">
            <Button
              type="button"
              variant="outline"
              disabled={isDemo || busy}
              title={isDemo ? "Demo accounts are read-only" : undefined}
              onClick={onSaveDraft}
            >
              {isSaving ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Save className="size-4" aria-hidden="true" />
              )}
              Save draft
            </Button>
            <Button
              type="button"
              disabled={publishDisabled}
              title={
                isDemo
                  ? "Demo accounts are read-only"
                  : issues.length > 0
                    ? "Resolve the publish checklist issues first"
                    : undefined
              }
              onClick={onPublish}
            >
              {isPublishing ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Send className="size-4" aria-hidden="true" />
              )}
              Publish assessment
            </Button>
          </div>

          <p className="text-xs text-muted-foreground">
            Once published, assessment details and questions cannot be edited.
            You can duplicate the assessment into a new draft if you need to
            make changes.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
