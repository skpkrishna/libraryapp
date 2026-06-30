"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth/useAuth";
import { Navbar } from "@/components/layout/Navbar";
import { Sidebar } from "@/components/layout/Sidebar";
import { Skeleton } from "@/components/ui/skeleton";

export default function ProtectedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { isAuthenticated, user, token } = useAuth();
  const router = useRouter();

  useEffect(() => {
    // Only redirect if we've determined there's no token (not just loading)
    if (token === null) {
      router.push("/login");
    }
  }, [token, router]);

  // Show loading state while we're checking auth
  if (token === null) {
    return (
      <div className="flex min-h-screen flex-col">
        <header className="sticky top-0 z-40 flex h-14 items-center border-b bg-background px-4">
          <Skeleton className="h-6 w-24" />
          <div className="ml-auto">
            <Skeleton className="h-8 w-20" />
          </div>
        </header>
        <div className="flex flex-1">
          <aside className="hidden md:flex md:w-60 md:flex-col md:border-r md:bg-muted/30 p-4">
            <div className="flex flex-col gap-2">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-8 w-full" />
              ))}
            </div>
          </aside>
          <main className="flex-1 p-6">
            <Skeleton className="h-8 w-48 mb-4" />
            <Skeleton className="h-64 w-full" />
          </main>
        </div>
      </div>
    );
  }

  // If not authenticated (token exists but is expired/invalid), redirect
  if (!isAuthenticated || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Skeleton className="h-8 w-32" />
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar role={user.role} />
        <main className="flex-1 overflow-y-auto p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
