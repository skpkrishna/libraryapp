import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act } from "@testing-library/react";
import React from "react";
import { AuthProvider, AuthContext, AuthContextValue } from "./AuthContext";

// Mock next/navigation
const mockPush = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: mockPush,
    replace: vi.fn(),
    back: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  }),
}));

// Mock sonner
vi.mock("sonner", () => ({
  toast: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

// Mock the API functions
vi.mock("@/lib/api/book-service", () => ({
  login: vi.fn(),
  refreshToken: vi.fn(),
}));

// Mock createApiClient to return a simple mock
vi.mock("@/lib/api/client", () => ({
  createApiClient: vi.fn(() => ({
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  })),
}));

/**
 * Helper to create a fake JWT token with the given payload.
 */
function createFakeJwt(payload: Record<string, unknown>): string {
  const header = { alg: "HS256", typ: "JWT" };
  const encode = (obj: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(obj)).toString("base64url");
  return `${encode(header)}.${encode(payload)}.fake-signature`;
}

/**
 * Helper component to consume and display auth context.
 */
function AuthConsumer({ onContext }: { onContext: (ctx: AuthContextValue) => void }) {
  const context = React.useContext(AuthContext);
  if (context) {
    onContext(context);
  }
  return (
    <div>
      <span data-testid="authenticated">
        {context?.isAuthenticated ? "true" : "false"}
      </span>
      <span data-testid="user-role">{context?.user?.role ?? "none"}</span>
      <span data-testid="token">{context?.token ?? "null"}</span>
    </div>
  );
}

describe("AuthContext", () => {
  let loginApi: ReturnType<typeof vi.fn>;
  let refreshTokenApi: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    vi.useFakeTimers();
    mockPush.mockClear();

    const bookService = await import("@/lib/api/book-service");
    loginApi = bookService.login as ReturnType<typeof vi.fn>;
    refreshTokenApi = bookService.refreshToken as ReturnType<typeof vi.fn>;
    loginApi.mockClear();
    refreshTokenApi.mockClear();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("provides initial unauthenticated state", () => {
    render(
      <AuthProvider>
        <AuthConsumer onContext={() => {}} />
      </AuthProvider>
    );

    expect(screen.getByTestId("authenticated").textContent).toBe("false");
    expect(screen.getByTestId("user-role").textContent).toBe("none");
    expect(screen.getByTestId("token").textContent).toBe("null");
  });

  it("login stores token and decodes user info", async () => {
    const now = Math.floor(Date.now() / 1000);
    const payload = { user_id: "u1", role: "admin", exp: now + 3600, iat: now };
    const fakeToken = createFakeJwt(payload);

    loginApi.mockResolvedValue({ access_token: fakeToken, token_type: "bearer" });

    let contextRef: AuthContextValue | null = null;

    render(
      <AuthProvider>
        <AuthConsumer onContext={(ctx) => { contextRef = ctx; }} />
      </AuthProvider>
    );

    await act(async () => {
      await contextRef!.login("user@test.com", "password123");
    });

    expect(screen.getByTestId("authenticated").textContent).toBe("true");
    expect(screen.getByTestId("user-role").textContent).toBe("admin");
    expect(loginApi).toHaveBeenCalledWith(expect.anything(), {
      email: "user@test.com",
      password: "password123",
    });
  });

  it("logout clears token and redirects to /login", async () => {
    const now = Math.floor(Date.now() / 1000);
    const payload = { user_id: "u1", role: "staff", exp: now + 3600, iat: now };
    const fakeToken = createFakeJwt(payload);

    loginApi.mockResolvedValue({ access_token: fakeToken, token_type: "bearer" });

    let contextRef: AuthContextValue | null = null;

    render(
      <AuthProvider>
        <AuthConsumer onContext={(ctx) => { contextRef = ctx; }} />
      </AuthProvider>
    );

    // Login first
    await act(async () => {
      await contextRef!.login("user@test.com", "pass");
    });

    expect(screen.getByTestId("authenticated").textContent).toBe("true");

    // Now logout
    act(() => {
      contextRef!.logout();
    });

    expect(screen.getByTestId("authenticated").textContent).toBe("false");
    expect(screen.getByTestId("token").textContent).toBe("null");
    expect(mockPush).toHaveBeenCalledWith("/login");
  });

  it("triggers token refresh when token is within 5 minutes of expiry", async () => {
    const now = Math.floor(Date.now() / 1000);
    // Token that will expire in 4 minutes (within 5 min threshold)
    const shortLivedPayload = { user_id: "u1", role: "member", exp: now + 240, iat: now };
    const shortLivedToken = createFakeJwt(shortLivedPayload);

    // New token from refresh
    const newPayload = { user_id: "u1", role: "member", exp: now + 3600, iat: now };
    const newToken = createFakeJwt(newPayload);

    loginApi.mockResolvedValue({ access_token: shortLivedToken, token_type: "bearer" });
    refreshTokenApi.mockResolvedValue({ access_token: newToken, token_type: "bearer" });

    let contextRef: AuthContextValue | null = null;

    render(
      <AuthProvider>
        <AuthConsumer onContext={(ctx) => { contextRef = ctx; }} />
      </AuthProvider>
    );

    await act(async () => {
      await contextRef!.login("user@test.com", "pass");
    });

    // Advance time past the refresh check interval (60 seconds)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(61_000);
    });

    expect(refreshTokenApi).toHaveBeenCalled();
  });

  it("redirects to /login when token refresh fails", async () => {
    const now = Math.floor(Date.now() / 1000);
    // Token expiring within 5 minutes
    const payload = { user_id: "u1", role: "member", exp: now + 200, iat: now };
    const fakeToken = createFakeJwt(payload);

    loginApi.mockResolvedValue({ access_token: fakeToken, token_type: "bearer" });
    refreshTokenApi.mockRejectedValue(new Error("Refresh failed"));

    let contextRef: AuthContextValue | null = null;

    render(
      <AuthProvider>
        <AuthConsumer onContext={(ctx) => { contextRef = ctx; }} />
      </AuthProvider>
    );

    await act(async () => {
      await contextRef!.login("user@test.com", "pass");
    });

    // Advance time past the refresh check interval
    await act(async () => {
      await vi.advanceTimersByTimeAsync(61_000);
    });

    expect(mockPush).toHaveBeenCalledWith("/login");
    expect(screen.getByTestId("authenticated").textContent).toBe("false");
  });

  it("exposes an API client through context", () => {
    let contextRef: AuthContextValue | null = null;

    render(
      <AuthProvider>
        <AuthConsumer onContext={(ctx) => { contextRef = ctx; }} />
      </AuthProvider>
    );

    expect(contextRef!.apiClient).toBeDefined();
    expect(contextRef!.apiClient.get).toBeDefined();
    expect(contextRef!.apiClient.post).toBeDefined();
  });
});
