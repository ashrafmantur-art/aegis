import type {
  AdminScanListResponse,
  AdminStats,
  AdminUser,
  AdminUserListResponse,
  ScanDetail,
  ScanListResponse,
  ScanResultSummary,
  TokenResponse,
  User,
} from "./types";
import { extractErrorMessage } from "./utils";

// In dev, next.config.mjs rewrites "/api/v1/*" to the FastAPI backend, so
// leaving this empty and calling relative paths works with zero config.
// In production, set NEXT_PUBLIC_API_URL to the backend's public origin.
const API_BASE = process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "";

export class ApiError extends Error {
  status: number;
  isCancelled: boolean;
  constructor(message: string, status: number, isCancelled = false) {
    super(message);
    this.status = status;
    this.isCancelled = isCancelled;
    this.name = "ApiError";
  }
}

const TOKEN_KEY = "aegis_access_token";

export const tokenStore = {
  get(): string | null {
    if (typeof window === "undefined") return null;
    return window.localStorage.getItem(TOKEN_KEY);
  },
  set(token: string) {
    window.localStorage.setItem(TOKEN_KEY, token);
  },
  clear() {
    window.localStorage.removeItem(TOKEN_KEY);
  },
};

async function request<T>(
  path: string,
  options: RequestInit = {},
  authed = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData) && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (authed) {
    const token = tokenStore.get();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}/api/v1${path}`, { ...options, headers });

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      /* non-JSON error body, ignore */
    }
    if (res.status === 401) tokenStore.clear();
    throw new ApiError(
      extractErrorMessage(body, `Request failed (${res.status})`),
      res.status,
    );
  }

  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// Auth -- calls the real endpoints in backend/app/api/v1/auth.py
// ---------------------------------------------------------------------------
export const authApi = {
  async register(input: {
    email: string;
    username: string;
    password: string;
    full_name?: string;
  }): Promise<User> {
    return request<User>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(input) },
      false,
    );
  },

  async login(email: string, password: string): Promise<TokenResponse> {
    // OAuth2PasswordRequestForm on the backend requires form-encoded body
    // with the field literally named "username" (it's treated as email).
    const form = new URLSearchParams();
    form.set("username", email);
    form.set("password", password);
    const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: form.toString(),
    });
    if (!res.ok) {
      let body: unknown = null;
      try {
        body = await res.json();
      } catch {
        /* ignore */
      }
      throw new ApiError(extractErrorMessage(body, "Invalid email or password"), res.status);
    }
    return res.json() as Promise<TokenResponse>;
  },

  async me(): Promise<User> {
    return request<User>("/auth/me", { method: "GET" });
  },

  async forgotPassword(email: string): Promise<{ detail: string; reset_token: string | null }> {
    return request(
      "/auth/forgot-password",
      { method: "POST", body: JSON.stringify({ email }) },
      false,
    );
  },

  async resetPassword(token: string, newPassword: string): Promise<User> {
    return request<User>(
      "/auth/reset-password",
      { method: "POST", body: JSON.stringify({ token, new_password: newPassword }) },
      false,
    );
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<User> {
    return request<User>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
  },
};

// ---------------------------------------------------------------------------
// Scan -- calls the real endpoints in backend/app/api/v1/scan.py
// ---------------------------------------------------------------------------
export const scanApi = {
  async list(page = 1, pageSize = 20): Promise<ScanListResponse> {
    return request<ScanListResponse>(
      `/scan/?page=${page}&page_size=${pageSize}`,
      { method: "GET" },
    );
  },

  async get(id: string): Promise<ScanDetail> {
    return request<ScanDetail>(`/scan/${id}`, { method: "GET" });
  },

  /**
   * Uses XMLHttpRequest (not fetch) specifically so we get real
   * `progress` events off actual bytes sent -- the upload page's progress
   * bar reflects genuine network progress, not a simulated timer.
   *
   * Resolves as soon as the backend accepts the file and dispatches it to
   * the Celery worker (HTTP 202) -- analysis itself runs in the
   * background. The returned row's `status` will be "processing", not
   * "completed"; call `scanApi.pollUntilDone(id)` (or poll `.get(id)`
   * yourself) to wait for the real result.
   *
   * `signal` lets the caller cancel an in-flight upload (e.g. a "Cancel"
   * button while the progress bar is still moving). A cancellation
   * rejects with `ApiError.isCancelled === true` so callers can tell it
   * apart from a genuine network failure and skip showing an error state.
   */
  upload(file: File, onProgress: (pct: number) => void, signal?: AbortSignal): Promise<ScanResultSummary> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/api/v1/scan/upload`);
      const token = tokenStore.get();
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);

      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
      };

      xhr.onload = () => {
        let body: unknown = null;
        try {
          body = JSON.parse(xhr.responseText);
        } catch {
          /* ignore parse failure, handled below */
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(body as ScanResultSummary);
        } else {
          if (xhr.status === 401) tokenStore.clear();
          reject(new ApiError(extractErrorMessage(body, `Upload failed (${xhr.status})`), xhr.status));
        }
      };

      xhr.onerror = () => reject(new ApiError("Network error during upload", 0));
      xhr.onabort = () => reject(new ApiError("Upload cancelled", 0, true));

      if (signal) {
        if (signal.aborted) {
          xhr.abort();
          return;
        }
        signal.addEventListener("abort", () => xhr.abort(), { once: true });
      }

      const form = new FormData();
      form.append("file", file);
      xhr.send(form);
    });
  },

  /**
   * Polls GET /scan/{id} until status leaves "pending"/"processing" (the
   * Celery worker, or the inline synchronous fallback, has finished), an
   * error occurs, or `timeoutMs` is exceeded. `onUpdate` fires on every
   * poll so callers can show live status, not just the final result.
   */
  async pollUntilDone(
    id: string,
    onUpdate?: (scan: ScanDetail) => void,
    { intervalMs = 1500, timeoutMs = 120_000 }: { intervalMs?: number; timeoutMs?: number } = {},
  ): Promise<ScanDetail> {
    const start = Date.now();
    for (;;) {
      const scan = await scanApi.get(id);
      onUpdate?.(scan);
      if (scan.status === "completed" || scan.status === "failed") return scan;
      if (Date.now() - start > timeoutMs) {
        throw new ApiError("Analysis is taking longer than expected. Refresh this page to check again.", 0);
      }
      await new Promise((r) => setTimeout(r, intervalMs));
    }
  },
};

// ---------------------------------------------------------------------------
// Admin -- calls the real endpoints in backend/app/api/v1/admin.py
// (all 403 for non-admin accounts; only shown/used when user.role === "admin")
// ---------------------------------------------------------------------------
export const adminApi = {
  async listUsers(page = 1, pageSize = 25): Promise<AdminUserListResponse> {
    return request<AdminUserListResponse>(`/admin/users?page=${page}&page_size=${pageSize}`, {
      method: "GET",
    });
  },

  async updateUser(
    userId: string,
    patch: { role?: string; is_active?: boolean },
  ): Promise<AdminUser> {
    return request<AdminUser>(`/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  },

  async deleteUser(userId: string): Promise<void> {
    await request<void>(`/admin/users/${userId}`, { method: "DELETE" });
  },

  async listAllScans(
    page = 1,
    pageSize = 25,
    filters: { risk_level?: string; status?: string } = {},
  ): Promise<AdminScanListResponse> {
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (filters.risk_level) params.set("risk_level", filters.risk_level);
    if (filters.status) params.set("status", filters.status);
    return request<AdminScanListResponse>(`/admin/scans?${params.toString()}`, { method: "GET" });
  },

  async stats(): Promise<AdminStats> {
    return request<AdminStats>("/admin/stats", { method: "GET" });
  },
};
