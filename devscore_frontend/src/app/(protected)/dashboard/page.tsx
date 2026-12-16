import type { Metadata } from "next";
import { ClipboardList, FileCheck2, History } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { StatCard } from "@/components/shared/stat-card";

export const metadata: Metadata = {
  title: "Candidate Dashboard",
};

export default function CandidateDashboardPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
        <p className="text-muted-foreground">
          Track your invitations, active attempts and assessment results.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard title="Invitations" value="0" icon={<ClipboardList className="size-4" />} />
        <StatCard title="Completed attempts" value="0" icon={<FileCheck2 className="size-4" />} />
        <StatCard title="Average score" value="—" icon={<History className="size-4" />} />
      </div>

      <EmptyState
        title="No invitations yet"
        description="When a recruiter invites you to an assessment, it will appear here."
        icon={<ClipboardList className="size-8" />}
      />
    </div>
  );
}
