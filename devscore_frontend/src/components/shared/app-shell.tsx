"use client";

import {
  BookOpen,
  BriefcaseBusiness,
  Building2,
  ClipboardList,
  KeyRound,
  LayoutDashboard,
  Menu,
  ShieldCheck,
  UserCog,
  UserRound,
  X,
} from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { LogoutButton } from "@/components/modules/auth/logout-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store/hooks";
import { setSidebarOpen, toggleSidebar } from "@/store/slices/ui-slice";
import { ROLE_HOME, type User, type UserRole } from "@/types/auth";

const NAV_ITEMS: Record<
  UserRole,
  Array<{ href: string; label: string; icon: typeof LayoutDashboard }>
> = {
  candidate: [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/dashboard/profile", label: "Profile", icon: UserCog },
  ],
  recruiter: [
    { href: "/recruiter", label: "Overview", icon: BriefcaseBusiness },
    { href: "/recruiter/assessments", label: "Assessments", icon: ClipboardList },
    { href: "/recruiter/problems", label: "Problems", icon: BookOpen },
    { href: "/recruiter/profile", label: "Profile", icon: Building2 },
  ],
  admin: [{ href: "/admin", label: "Admin", icon: ShieldCheck }],
};

const ROLE_LABEL: Record<UserRole, string> = {
  candidate: "Candidate",
  recruiter: "Recruiter",
  admin: "Admin",
};

export function AppShell({
  user: initialUser,
  children,
}: {
  user: User;
  children: ReactNode;
}) {
  const { user } = useAuth(initialUser);
  const currentUser = user ?? initialUser;
  const dispatch = useAppDispatch();
  const sidebarOpen = useAppSelector((state) => state.ui.sidebarOpen);
  const navItems = [
    ...NAV_ITEMS[currentUser.role],
    { href: "/account/security", label: "Security", icon: KeyRound },
  ];
  const home = ROLE_HOME[currentUser.role];

  return (
    <div className="flex min-h-screen flex-1 bg-background">
      {sidebarOpen ? (
        <button
          type="button"
          aria-label="Close sidebar"
          className="fixed inset-0 z-30 bg-black/40 md:hidden"
          onClick={() => dispatch(setSidebarOpen(false))}
        />
      ) : null}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r bg-card transition-transform md:static md:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b px-4">
          <Link href={home} className="text-lg font-semibold tracking-tight">
            DevScore
          </Link>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="md:hidden"
            aria-label="Close menu"
            onClick={() => dispatch(setSidebarOpen(false))}
          >
            <X className="size-4" />
          </Button>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Primary">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className="flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
              >
                <Icon className="size-4" aria-hidden="true" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="border-t p-4">
          <div className="mb-3 flex items-start gap-3">
            <div className="flex size-9 shrink-0 items-center justify-center rounded-full bg-muted">
              {currentUser.role === "candidate" ? (
                <UserRound className="size-4" aria-hidden="true" />
              ) : currentUser.role === "recruiter" ? (
                <Building2 className="size-4" aria-hidden="true" />
              ) : (
                <ShieldCheck className="size-4" aria-hidden="true" />
              )}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium">
                {currentUser.full_name || currentUser.email}
              </p>
              <div className="mt-1 flex flex-wrap gap-1">
                <Badge variant="secondary">{ROLE_LABEL[currentUser.role]}</Badge>
                {currentUser.is_demo ? (
                  <Badge variant="warning">Demo</Badge>
                ) : null}
              </div>
            </div>
          </div>
          <LogoutButton />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center gap-3 border-b bg-card px-4 md:hidden">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Open menu"
            onClick={() => dispatch(toggleSidebar())}
          >
            <Menu className="size-5" />
          </Button>
          <span className="font-semibold">DevScore</span>
        </header>
        <main className="flex-1 p-4 md:p-8">{children}</main>
      </div>
    </div>
  );
}
