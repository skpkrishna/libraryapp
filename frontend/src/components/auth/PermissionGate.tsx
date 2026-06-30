"use client";

import { useAuth } from "@/lib/auth/useAuth";
import { canPerformAction } from "@/lib/auth/roles";

export interface PermissionGateProps {
  action: string;
  children: React.ReactNode;
  fallback?: React.ReactNode;
}

/**
 * Conditionally renders children based on whether the current user's role
 * is permitted to perform the specified action.
 * Hides UI action buttons for operations the user cannot perform.
 */
export function PermissionGate({
  action,
  children,
  fallback = null,
}: PermissionGateProps) {
  const { user } = useAuth();

  if (!user || !canPerformAction(user.role, action)) {
    return <>{fallback}</>;
  }

  return <>{children}</>;
}
