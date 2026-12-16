import type { Metadata } from "next";
import { BookOpen, ClipboardList, Coins } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { StatCard } from "@/components/shared/stat-card";

export const metadata: Metadata = {
  title: "Recruiter Overview",
};

export default function RecruiterPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Recruiter Overview</h1>
        <p className="text-muted-foreground">
          Manage your problem bank, assessments and candidate pipeline.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard title="Active assessments" value="0" icon={<ClipboardList className="size-4" />} />
        <StatCard title="Problems" value="0" icon={<BookOpen className="size-4" />} />
        <StatCard title="Credits" value="—" icon={<Coins className="size-4" />} />
      </div>

      <EmptyState
        title="No assessments yet"
        description="Create your first assessment to start inviting candidates."
        icon={<ClipboardList className="size-8" />}
      />
    </div>
  );
}
