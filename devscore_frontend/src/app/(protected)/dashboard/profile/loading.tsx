import { Skeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="space-y-2">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-4 w-full max-w-xl" />
      </div>
      <Skeleton className="h-48" />
      <Skeleton className="h-96" />
      <Skeleton className="h-40" />
      <Skeleton className="h-36" />
    </div>
  );
}
