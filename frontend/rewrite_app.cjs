const fs = require("fs");
const fs = { writeFileSync, readFileSync };
const content = `import { useEffect, useState } from "react";
import type { AuthTokens, UserProfile } from "./lib/types";
import { apiClient } from "./lib/api";
import { AuthContext } from "./contexts/AuthContext";
import AuthPage from "./pages/AuthPage";
import CitizenShell from "./pages/citizen/CitizenShell";
import StaffShell from "./pages/staff/StaffShell";
import "./styles.css";

const AUTH_STORAGE_KEY = "ucrp_frontend_auth_v1";

interface StoredAuth {
  tokens: AuthTokens;
  user: UserProfile;
}

export default function App() {
  const [tokens, setTokens] = useState<AuthTokens | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [booting, setBooting] = useState(true);
  const [loadingAuth, setLoadingAuth] = useState(false);
  const [authError, setAuthError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    try {
      const raw = localStorage.getItem(AUTH_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as StoredAuth;
        setTokens(parsed.tokens);
        setUser(parsed.user);
      }
    } catch {
      localStorage.removeItem(AUTH_STORAGE_KEY);
    } finally {
      setBooting(false);
    }
  }, []);

  const persistAuth = (nextTokens: AuthTokens, nextUser: UserProfile) => {
    setTokens(nextTokens);
    setUser(nextUser);
    localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify({ tokens: nextTokens, user: nextUser }));
  };

  const clearAuth = () => {
    setTokens(null);
    setUser(null);
    localStorage.removeItem(AUTH_STORAGE_KEY);
  };

  const apiRequest = async <T,>(
    path: string,
    options: { method?: "GET" | "POST" | "PATCH" | "DELETE"; body?: unknown; formData?: FormData } = {}
  ): Promise<T> => {
    if (!tokens) throw new Error("Session expired. Please login again.");
    try {
      return await apiClient.request<T>(path, { ...options, token: tokens.access_token });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Request failed";
      const isAuthError =
        message.toLowerCase().includes("credentials") || message.toLowerCase().includes("token");
      if (!isAuthError || !tokens.refresh_token) throw error;
      const refreshed = await apiClient.refresh(tokens.refresh_token);
      const me = await apiClient.request<UserProfile>("/api/v1/auth/me", {
        token: refreshed.access_token,
      });
      persistAuth(refreshed, me);
      return apiClient.request<T>(path, { ...options, token: refreshed.access_token });
    }
  };

  const onLogin = async (email: string, password: string) => {
    setLoadingAuth(true);
    setAuthError("");
    try {
      const authTokens = await apiClient.login(email, password);
      const me = await apiClient.request<UserProfile>("/api/v1/auth/me", {
        token: authTokens.access_token,
      });
      persistAuth(authTokens, me);
      setNotice("Welcome back. Session secured.");
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Login failed");
    } finally {
      setLoadingAuth(false);
    }
  };

  const onRegister = async (payload: {
    full_name: string;
    email: string;
    password: string;
    phone: string;
  }) => {
    setLoadingAuth(true);
    setAuthError("");
    try {
      await apiClient.register(payload);
      setNotice("Registration complete. You can log in now.");
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Registration failed");
    } finally {
      setLoadingAuth(false);
    }
  };

  const onLogout = async () => {
    if (tokens?.refresh_token) {
      try {
        await apiClient.logout(tokens.access_token, tokens.refresh_token);
      } catch {
        // ignore
      }
    }
    clearAuth();
  };

  if (booting) return <div className="center-screen">Booting portal...</div>;

  if (!tokens || !user) {
    return (
      <AuthPage
        onLogin={onLogin}
        onRegister={onRegister}
        loading={loadingAuth}
        error={authError}
        notice={notice}
      />
    );
  }

  const sharedShellProps = { user, onLogout, notice, setNotice, apiRequest };

  return (
    <AuthContext.Provider value={{ user, tokens, onLogout, apiRequest }}>
      {user.role === "citizen" ? (
        <CitizenShell {...sharedShellProps} />
      ) : (
        <StaffShell {...sharedShellProps} />
      )}
    </AuthContext.Provider>
  );
}
`;
fs.writeFileSync('src/App.tsx', content, 'utf8');
console.log('Done: ' + fs.readFileSync('src/App.tsx', 'utf8').split('\n').length + ' lines');
