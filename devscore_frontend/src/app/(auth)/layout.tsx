import Link from "next/link";
import type { ReactNode } from "react";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center bg-muted/30 p-4 py-10">
      <Link
        href="/"
        className="mb-6 text-2xl font-semibold tracking-tight"
      >
        DevScore
      </Link>
      <div className="w-full max-w-lg">{children}</div>
    </div>
  );
}
