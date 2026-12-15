"use client";

import { AlertTriangle } from "lucide-react";

import { Button } from "@/components/ui/button";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body>
        <main className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 py-24 text-center">
          <AlertTriangle className="size-10 text-destructive" aria-hidden />
          <h1 className="text-2xl font-semibold">Application error</h1>
          <p className="max-w-md text-sm text-muted-foreground">{error.message}</p>
          <Button onClick={reset}>Reload</Button>
        </main>
      </body>
    </html>
  );
}
