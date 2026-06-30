"use client";

import { useContext } from "react";
import { AxiosInstance } from "axios";
import { AuthContext, AuthContextValue } from "@/lib/auth/AuthContext";

/**
 * Hook to access the full auth context value.
 * Must be used within an AuthProvider.
 */
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}

/**
 * Hook to access the configured Axios API client.
 * The client automatically attaches the Authorization header and handles 401s.
 * Must be used within an AuthProvider.
 */
export function useApiClient(): AxiosInstance {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useApiClient must be used within an AuthProvider");
  }
  return context.apiClient;
}
