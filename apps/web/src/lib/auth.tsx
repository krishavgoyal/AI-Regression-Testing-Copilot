"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { ApiError, api } from "@/lib/api";

type AuthState = {
  token: string | null;
  email: string | null;
  ready: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, fullName?: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthState | null>(null);

const TOKEN_KEY = "copilot_token";
const EMAIL_KEY = "copilot_email";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [email, setEmail] = useState<string | null>(null);
  const [ready, setReady] = useState(false);

  // Hydrate from localStorage once on mount.
  useEffect(() => {
    const storedToken = localStorage.getItem(TOKEN_KEY);
    const storedEmail = localStorage.getItem(EMAIL_KEY);

    async function hydrate() {
      if (!storedToken) {
        if (storedEmail) setEmail(storedEmail);
        setReady(true);
        return;
      }

      try {
        await api("/auth/me", {}, storedToken);
        setToken(storedToken);
        if (storedEmail) setEmail(storedEmail);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          localStorage.removeItem(TOKEN_KEY);
          localStorage.removeItem(EMAIL_KEY);
        } else {
          setToken(storedToken);
          if (storedEmail) setEmail(storedEmail);
        }
      } finally {
        setReady(true);
      }
    }

    void hydrate();
  }, []);

  const persist = useCallback((accessToken: string, nextEmail: string) => {
    localStorage.setItem(TOKEN_KEY, accessToken);
    localStorage.setItem(EMAIL_KEY, nextEmail);
    setToken(accessToken);
    setEmail(nextEmail);
  }, []);

  const signIn = useCallback(
    async (nextEmail: string, password: string) => {
      const res = await api<{ access_token: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: nextEmail, password }),
      });
      persist(res.access_token, nextEmail);
    },
    [persist]
  );

  const signUp = useCallback(
    async (nextEmail: string, password: string, fullName?: string) => {
      const res = await api<{ access_token: string }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ email: nextEmail, password, full_name: fullName || null }),
      });
      persist(res.access_token, nextEmail);
    },
    [persist]
  );

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(EMAIL_KEY);
    setToken(null);
    setEmail(null);
  }, []);

  return (
    <AuthContext.Provider value={{ token, email, ready, signIn, signUp, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}
