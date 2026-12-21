import { ShieldCheck } from "lucide-react";

export function DemoReadonlyBanner({ message }: { message: string }) {
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-lg border border-warning/50 bg-warning/10 p-4 text-sm"
    >
      <ShieldCheck
        className="mt-0.5 size-5 shrink-0 text-warning"
        aria-hidden="true"
      />
      <div className="space-y-1">
        <p className="font-medium">Demo accounts are read-only</p>
        <p className="text-muted-foreground">{message}</p>
      </div>
    </div>
  );
}
