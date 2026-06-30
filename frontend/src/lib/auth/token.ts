import { jwtDecode } from "jwt-decode";
import type { DecodedToken } from "@/types/auth";

/**
 * Safely decodes a JWT token string into its payload.
 * Returns null if the token is invalid or cannot be decoded.
 */
export function decodeToken(token: string): DecodedToken | null {
  try {
    return jwtDecode<DecodedToken>(token);
  } catch {
    return null;
  }
}

/**
 * Checks whether a JWT token has expired based on its `exp` claim.
 * Returns true if the token is expired or cannot be decoded.
 */
export function isTokenExpired(token: string): boolean {
  const decoded = decodeToken(token);
  if (!decoded) return true;

  const now = Math.floor(Date.now() / 1000);
  return now >= decoded.exp;
}

/**
 * Determines whether a token should be refreshed.
 * Returns true if the token has 300 seconds (5 minutes) or less remaining before expiry.
 * Returns true if the token cannot be decoded.
 */
export function shouldRefreshToken(token: string): boolean {
  const decoded = decodeToken(token);
  if (!decoded) return true;

  const now = Math.floor(Date.now() / 1000);
  const remaining = decoded.exp - now;
  return remaining <= 300;
}
