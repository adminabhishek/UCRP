import { createContext, useContext } from "react";
import type { AuthTokens, UserProfile } from "../lib/types";

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  formData?: FormData;
}

export interface AuthContextValue {
  user: UserProfile;
  tokens: AuthTokens;
  onLogout: () => Promise<void>;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside an authenticated context");
  return ctx;
}
