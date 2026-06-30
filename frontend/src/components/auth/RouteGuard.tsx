"use client";

import { useEffect } from "react";
import { useRouter, usePathname } from "next/navigation";
import { toast } from "sonner";

import { useAuth } from "@/lib/auth/useAuth";
import { canAccessRoute } from "@/lib/auth/roles";
import type { Role } from "@/types/auth";

export interface RouteGuardProps {
  allowedRoles: Role[];
  children: React.ReactNode;
}

/**
 * Protects routes by checking authentication and role-based access.
 * - Redirects unauthenticated users to /login
 * - Redirects authenticated users with insufficient roles to /dashboard with a toast
 * - Renders children only when the user is authenticated and authorized
 */
export function RouteGuard({ allowedRoles, children }: RouteGuardProps) {
  const { isAuthenticated, user } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!isAuthenticated) {
      router.replace("/login");
      return;
    }

    if (user && !allowedRoles.includes(user.role)) {
      toast.error("Insufficient permissions");
      router.replace("/dashboard");
    }
  }, [isAuthenticated, user, allowedRoles, router, pathname]);

  // Don't render protected content until checks pass
  if (!isAuthenticated) {
    return null;
  }

  if (!user || !allowedRoles.includes(user.role)) {
    return null;
  }

  return <>{children}</>;
}
