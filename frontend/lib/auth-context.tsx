"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { api, ApiError } from "./api";
import type { CartResponse, UserProfile } from "./types";

const TOKEN_STORAGE_KEY = "twiggy_genie_jwt";
const SESSION_STORAGE_KEY = "twiggy_genie_session_id";

interface AuthContextValue {
  token: string | null;
  profile: UserProfile | null;
  cart: CartResponse | null;
  sessionId: string | null;
  loading: boolean;
  setSessionId: (id: string | null) => void;
  setCart: (cart: CartResponse | null) => void;
  loginWithToken: (token: string) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
  refreshCart: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [sessionId, setSessionIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const setSessionId = useCallback((id: string | null) => {
    setSessionIdState(id);
    if (typeof window !== "undefined") {
      if (id) window.localStorage.setItem(SESSION_STORAGE_KEY, id);
      else window.localStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setProfile(null);
    setCart(null);
    setSessionId(null);
    if (typeof window !== "undefined") {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
      window.localStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, [setSessionId]);

  const loadUserData = useCallback(
    async (activeToken: string) => {
      try {
        const [prof, cartData] = await Promise.all([
          api.getProfile(activeToken),
          api.getCart(activeToken),
        ]);
        setProfile(prof);
        setCart(cartData);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          logout();
        }
        throw err;
      }
    },
    [logout]
  );

  useEffect(() => {
    let active = true;
    const hydrate = async () => {
      const savedToken =
        typeof window !== "undefined"
          ? window.localStorage.getItem(TOKEN_STORAGE_KEY)
          : null;
      const savedSession =
        typeof window !== "undefined"
          ? window.localStorage.getItem(SESSION_STORAGE_KEY)
          : null;

      if (!savedToken) {
        if (active) {
          if (savedSession) setSessionIdState(savedSession);
          setLoading(false);
        }
        return;
      }

      if (active) {
        if (savedSession) setSessionIdState(savedSession);
        setToken(savedToken);
      }

      try {
        await loadUserData(savedToken);
      } catch {
        // Error handled inside loadUserData for 401
      } finally {
        if (active) setLoading(false);
      }
    };

    void hydrate();
    return () => {
      active = false;
    };
  }, [loadUserData]);

  const loginWithToken = useCallback(
    async (newToken: string) => {
      if (typeof window !== "undefined") {
        window.localStorage.setItem(TOKEN_STORAGE_KEY, newToken);
      }
      setToken(newToken);
      await loadUserData(newToken);
    },
    [loadUserData]
  );

  const refreshProfile = useCallback(async () => {
    if (!token) return;
    const prof = await api.getProfile(token);
    setProfile(prof);
  }, [token]);

  const refreshCart = useCallback(async () => {
    if (!token) return;
    const cartData = await api.getCart(token);
    setCart(cartData);
  }, [token]);

  return (
    <AuthContext.Provider
      value={{
        token,
        profile,
        cart,
        sessionId,
        loading,
        setSessionId,
        setCart,
        loginWithToken,
        logout,
        refreshProfile,
        refreshCart,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
