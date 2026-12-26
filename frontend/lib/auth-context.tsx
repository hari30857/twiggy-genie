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

const SESSION_STORAGE_KEY = "twiggy_genie_session_id";

interface AuthContextValue {
  isAuthenticated: boolean;
  profile: UserProfile | null;
  cart: CartResponse | null;
  sessionId: string | null;
  loading: boolean;
  setSessionId: (id: string | null) => void;
  setCart: (cart: CartResponse | null) => void;
  refreshSession: () => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  refreshCart: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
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

  const clearLocalSession = useCallback(() => {
    setProfile(null);
    setCart(null);
    setSessionId(null);
  }, [setSessionId]);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      // Clear local UI state even if network call fails
    } finally {
      clearLocalSession();
    }
  }, [clearLocalSession]);

  const loadUserData = useCallback(async () => {
    try {
      const [prof, cartData] = await Promise.all([
        api.getProfile(),
        api.getCart(),
      ]);
      setProfile(prof);
      setCart(cartData);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearLocalSession();
      }
      throw err;
    }
  }, [clearLocalSession]);

  useEffect(() => {
    let active = true;
    const hydrate = async () => {
      const savedSession =
        typeof window !== "undefined"
          ? window.localStorage.getItem(SESSION_STORAGE_KEY)
          : null;

      if (active && savedSession) {
        setSessionIdState(savedSession);
      }

      try {
        await loadUserData();
      } catch {
        // 401 means unauthenticated; handled cleanly in loadUserData
      } finally {
        if (active) setLoading(false);
      }
    };

    void hydrate();
    return () => {
      active = false;
    };
  }, [loadUserData]);

  const refreshSession = useCallback(async () => {
    await loadUserData();
  }, [loadUserData]);

  const refreshProfile = useCallback(async () => {
    const prof = await api.getProfile();
    setProfile(prof);
  }, []);

  const refreshCart = useCallback(async () => {
    const cartData = await api.getCart();
    setCart(cartData);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        isAuthenticated: Boolean(profile),
        profile,
        cart,
        sessionId,
        loading,
        setSessionId,
        setCart,
        refreshSession,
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
