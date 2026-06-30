import { describe, it, expect, vi, afterEach } from "vitest";
import { decodeToken, isTokenExpired, shouldRefreshToken } from "./token";

/**
 * Helper to create a fake JWT token with the given payload.
 * JWT format: base64url(header).base64url(payload).signature
 */
function createFakeJwt(payload: Record<string, unknown>): string {
  const header = { alg: "HS256", typ: "JWT" };
  const encode = (obj: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(obj)).toString("base64url");
  return `${encode(header)}.${encode(payload)}.fake-signature`;
}

describe("decodeToken", () => {
  it("decodes a valid JWT token payload", () => {
    const payload = { user_id: "user-1", role: "admin", exp: 9999999999, iat: 1000000000 };
    const token = createFakeJwt(payload);

    const result = decodeToken(token);

    expect(result).toEqual(payload);
  });

  it("returns null for an invalid token string", () => {
    expect(decodeToken("not-a-jwt")).toBeNull();
  });

  it("returns null for an empty string", () => {
    expect(decodeToken("")).toBeNull();
  });

  it("returns null for a token with invalid base64", () => {
    expect(decodeToken("a.!!!.c")).toBeNull();
  });
});

describe("isTokenExpired", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("returns false for a token with future exp", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2024-01-01T00:00:00Z"));

    const payload = {
      user_id: "user-1",
      role: "member",
      exp: Math.floor(new Date("2024-01-02T00:00:00Z").getTime() / 1000),
      iat: Math.floor(new Date("2024-01-01T00:00:00Z").getTime() / 1000),
    };
    const token = createFakeJwt(payload);

    expect(isTokenExpired(token)).toBe(false);
  });

  it("returns true for a token with past exp", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2024-01-02T00:00:00Z"));

    const payload = {
      user_id: "user-1",
      role: "member",
      exp: Math.floor(new Date("2024-01-01T00:00:00Z").getTime() / 1000),
      iat: Math.floor(new Date("2023-12-31T00:00:00Z").getTime() / 1000),
    };
    const token = createFakeJwt(payload);

    expect(isTokenExpired(token)).toBe(true);
  });

  it("returns true when current time equals exp exactly", () => {
    vi.useFakeTimers();
    const expTime = Math.floor(new Date("2024-06-15T12:00:00Z").getTime() / 1000);
    vi.setSystemTime(new Date(expTime * 1000));

    const payload = { user_id: "user-1", role: "staff", exp: expTime, iat: expTime - 3600 };
    const token = createFakeJwt(payload);

    expect(isTokenExpired(token)).toBe(true);
  });

  it("returns true for an invalid token", () => {
    expect(isTokenExpired("garbage")).toBe(true);
  });
});

describe("shouldRefreshToken", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("returns true when token has exactly 300 seconds remaining", () => {
    vi.useFakeTimers();
    const now = Math.floor(Date.now() / 1000);
    vi.setSystemTime(new Date(now * 1000));

    const payload = { user_id: "user-1", role: "member", exp: now + 300, iat: now - 3600 };
    const token = createFakeJwt(payload);

    expect(shouldRefreshToken(token)).toBe(true);
  });

  it("returns true when token has less than 300 seconds remaining", () => {
    vi.useFakeTimers();
    const now = Math.floor(Date.now() / 1000);
    vi.setSystemTime(new Date(now * 1000));

    const payload = { user_id: "user-1", role: "staff", exp: now + 100, iat: now - 3600 };
    const token = createFakeJwt(payload);

    expect(shouldRefreshToken(token)).toBe(true);
  });

  it("returns false when token has more than 300 seconds remaining", () => {
    vi.useFakeTimers();
    const now = Math.floor(Date.now() / 1000);
    vi.setSystemTime(new Date(now * 1000));

    const payload = { user_id: "user-1", role: "admin", exp: now + 600, iat: now - 3600 };
    const token = createFakeJwt(payload);

    expect(shouldRefreshToken(token)).toBe(false);
  });

  it("returns true for an expired token", () => {
    vi.useFakeTimers();
    const now = Math.floor(Date.now() / 1000);
    vi.setSystemTime(new Date(now * 1000));

    const payload = { user_id: "user-1", role: "member", exp: now - 60, iat: now - 7200 };
    const token = createFakeJwt(payload);

    expect(shouldRefreshToken(token)).toBe(true);
  });

  it("returns true for an invalid token", () => {
    expect(shouldRefreshToken("invalid-token")).toBe(true);
  });
});
