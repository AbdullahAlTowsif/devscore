import type { Metadata } from "next";
import { Activity, Building2, Users } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { StatCard } from "@/components/shared/stat-card";

export const metadata: Metadata = {
  title: "Admin",
};

export default function AdminPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Admin</h1>
        <p className="text-muted-foreground">
          Platform overview, user management and moderation.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard title="Users" value="—" icon={<Users className="size-4" />} />
        <StatCard title="Companies" value="—" icon={<Building2 className="size-4" />} />
        <StatCard title="Activity" value="—" icon={<Activity className="size-4" />} />
      </div>

      <EmptyState
        title="Admin tools are coming soon"
        description="User management, moderation and platform analytics arrive in later steps."
        icon={<Activity className="size-8" />}
      />
    </div>
  );
}
