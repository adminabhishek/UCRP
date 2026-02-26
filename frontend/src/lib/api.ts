import type { AuthTokens } from "./types";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

type Method = "GET" | "POST" | "PATCH" | "DELETE";

interface RequestOptions {
  method?: Method;
  token?: string;
  body?: unknown;
  formData?: FormData;
}

export class ApiClient {
  private readonly baseUrl: string;

  constructor(baseUrl = BASE_URL) {
    this.baseUrl = baseUrl;
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const { method = "GET", token, body, formData } = options;

    const headers: Record<string, string> = {};
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    if (body && !formData) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetch(`${this.baseUrl}${path}`, {
      method,
      headers,
      body: formData ?? (body ? JSON.stringify(body) : undefined),
    });

    if (response.status === 204) {
      return undefined as T;
    }

    const contentType = response.headers.get("content-type") ?? "";
    const payload = contentType.includes("application/json")
      ? await response.json()
      : await response.text();

    if (!response.ok) {
      let message = "Request failed";
      if (typeof payload === "string") {
        message = payload;
      } else if (payload?.detail === "Validation failed" && Array.isArray(payload?.errors)) {
        const compact = payload.errors
          .slice(0, 4)
          .map((err: { field?: string; message?: string }) => `${err.field ?? "field"}: ${err.message ?? "invalid"}`)
          .join("; ");
        message = compact || "Validation failed";
      } else if (typeof payload?.detail === "string") {
        message = payload.detail;
      }
      throw new Error(message);
    }

    return payload as T;
  }

  login(email: string, password: string): Promise<AuthTokens> {
    return this.request<AuthTokens>("/api/v1/auth/login", {
      method: "POST",
      body: { email, password },
    });
  }

  register(payload: {
    email: string;
    full_name: string;
    password: string;
    phone?: string;
    role?: string;
  }): Promise<unknown> {
    return this.request("/api/v1/auth/register", {
      method: "POST",
      body: { role: "citizen", ...payload },
    });
  }

  refresh(refreshToken: string): Promise<AuthTokens> {
    return this.request<AuthTokens>("/api/v1/auth/refresh", {
      method: "POST",
      body: { refresh_token: refreshToken },
    });
  }

  logout(token: string, refreshToken: string): Promise<void> {
    return this.request<void>("/api/v1/auth/logout", {
      method: "POST",
      token,
      body: { refresh_token: refreshToken },
    });
  }
}

export const apiClient = new ApiClient();
