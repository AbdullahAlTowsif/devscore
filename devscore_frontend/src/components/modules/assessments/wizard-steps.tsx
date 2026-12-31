import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

export const ASSESSMENT_WIZARD_STEPS = [
  {
    number: 1,
    title: "Details",
    description: "Title, instructions and duration",
  },
  {
    number: 2,
    title: "Questions",
    description: "Pick and order problems",
  },
  {
    number: 3,
    title: "Scoring & Rules",
    description: "Pass mark and shuffling",
  },
  {
    number: 4,
    title: "Review",
    description: "Check the full assessment",
  },
  {
    number: 5,
    title: "Publish",
    description: "Save a draft or publish",
  },
] as const;

export function WizardSteps({ currentStep }: { currentStep: number }) {
  return (
    <nav aria-label="Assessment creation steps">
      <ol className="grid gap-2 sm:grid-cols-5">
        {ASSESSMENT_WIZARD_STEPS.map((step) => {
          const isCurrent = step.number === currentStep;
          const isComplete = step.number < currentStep;
          return (
            <li
              key={step.number}
              aria-current={isCurrent ? "step" : undefined}
              className={cn(
                "flex items-start gap-2 rounded-lg border p-3",
                isCurrent && "border-primary bg-primary/5",
                isComplete && "bg-muted/40"
              )}
            >
              <span
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-full border text-xs font-semibold",
                  isCurrent &&
                    "border-primary bg-primary text-primary-foreground",
                  isComplete &&
                    "border-primary/40 bg-primary/10 text-primary"
                )}
                aria-hidden="true"
              >
                {isComplete ? <Check className="size-3.5" /> : step.number}
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-medium">{step.title}</span>
                <span className="hidden text-xs text-muted-foreground lg:block">
                  {step.description}
                </span>
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
