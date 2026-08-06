"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient, type UserRead } from "./api";

type AuthCtx = {
  user: UserRead | null;
  isLoading: boolean;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthCtx>({
  user: null,
  isLoading: true,
  signOut: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [hasToken, setHasToken] = useState(false);
  const qc = useQueryClient();

  useEffect(() => {
    setHasToken(!!sessionStorage.getItem("ethiksa_session"));
    setReady(true);
  }, []);

  const { data: user, isLoading } = useQuery({
    queryKey: ["me"],
    queryFn: apiClient.me,
    enabled: ready && hasToken,
    retry: false,
    staleTime: 2 * 60 * 1000,
  });

  async function signOut() {
    try { await apiClient.logout(); } catch {}
    sessionStorage.removeItem("ethiksa_session");
    qc.clear();
    window.location.replace("/login");
  }

  return (
    <AuthContext.Provider
      value={{
        user: user ?? null,
        isLoading: !ready || (ready && hasToken && isLoading),
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
