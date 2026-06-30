"use client";

import React, {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { AxiosInstance } from "axios";
import { toast } from "sonner";

import type { DecodedToken } from "@/types/auth";
import { decodeToken, isTokenExpired, shouldRefreshToken } from "@/lib/auth/token";
import { createApiClient } from "@/lib/api/client";
import {
  login as loginApi,
  refreshToken as refreshTokenApi,
} from "@/lib/api/book-service";

export interface AuthContextValue {
  token: string | null;
  user: DecodedToken | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshToken: () => Promise<void>;
  apiClient: AxiosInstance;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

const TOKEN_REFRESH_CHECK_INTERVAL = 60_000; // Check every 60 seconds

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<DecodedToken | null>(null);
  const refreshTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const isRefreshingRef = useRef(false);

  // Use a ref for the token so the Axios client always reads the latest value
  const tokenRef = useRef<string | null>(null);
  tokenRef.current = token;

  const isAuthenticated = token !== null && user !== null && !isTokenExpired(token);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    tokenRef.current = null;
    router.push("/login");
  }, [router]);

  // Create the API client once, using refs to access current token/logout
  const apiClient = useMemo(() => {
    return createApiClient({
      getToken: () => tokenRef.current,
      onUnauthorized: () => {
        setToken(null);
        setUser(null);
        tokenRef.current = null;
        router.push("/login");
      },
      showToast: (message: string) => toast.error(message),
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRefreshToken = useCallback(async () => {
    if (isRefreshingRef.current) return;
    if (!tokenRef.current) return;

    isRefreshingRef.current = true;
    try {
      const response = await refreshTokenApi(apiClient);
      const newToken = response.access_token;
      const decoded = decodeToken(newToken);

      if (!decoded) {
        // Token is invalid, log out
        logout();
        return;
      }

      setToken(newToken);
      setUser(decoded);
      tokenRef.current = newToken;
    } catch {
      // Refresh failed — clear session and redirect to login
      logout();
    } finally {
      isRefreshingRef.current = false;
    }
  }, [apiClient, logout]);

  const handleLogin = useCallback(
    async (email: string, password: string) => {
      const response = await loginApi(apiClient, { email, password });
      const newToken = response.access_token;
      const decoded = decodeToken(newToken);

      if (!decoded) {
        throw new Error("Failed to decode token");
      }

      setToken(newToken);
      setUser(decoded);
      tokenRef.current = newToken;
    },
    [apiClient]
  );

  // Set up token refresh interval
  useEffect(() => {
    if (!token) {
      // Clear timer when logged out
      if (refreshTimerRef.current) {
        clearInterval(refreshTimerRef.current);
        refreshTimerRef.current = null;
      }
      return;
    }

    refreshTimerRef.current = setInterval(() => {
      const currentToken = tokenRef.current;
      if (currentToken && shouldRefreshToken(currentToken)) {
        handleRefreshToken();
      }
    }, TOKEN_REFRESH_CHECK_INTERVAL);

    return () => {
      if (refreshTimerRef.current) {
        clearInterval(refreshTimerRef.current);
        refreshTimerRef.current = null;
      }
    };
  }, [token, handleRefreshToken]);

  const contextValue: AuthContextValue = useMemo(
    () => ({
      token,
      user,
      isAuthenticated,
      login: handleLogin,
      logout,
      refreshToken: handleRefreshToken,
      apiClient,
    }),
    [token, user, isAuthenticated, handleLogin, logout, handleRefreshToken, apiClient]
  );

  return (
    <AuthContext.Provider value={contextValue}>{children}</AuthContext.Provider>
  );
}
