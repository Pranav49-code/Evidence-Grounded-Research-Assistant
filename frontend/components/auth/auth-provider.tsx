"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { apiClient } from "@/lib/api";
import type { AuthUser, LoginRequest, RegisterRequest, UpdateProfileRequest } from "@/types";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (payload: LoginRequest) => Promise<AuthUser>;
  register: (payload: RegisterRequest) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<AuthUser | null>;
  updateProfile: (payload: UpdateProfileRequest) => Promise<AuthUser>;
  uploadProfilePhoto: (file: File) => Promise<AuthUser>;
  deleteProfilePhoto: () => Promise<AuthUser>;
}

const AuthContext = React.createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<AuthUser | null>(null);
  const [loading, setLoading] = React.useState(true);
  const router = useRouter();

  const refreshUser = React.useCallback(async () => {
    try {
      const currentUser = await apiClient.me();
      setUser(currentUser);
      return currentUser;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = React.useCallback(async (payload: LoginRequest) => {
    const authenticated = await apiClient.login(payload);
    setUser(authenticated);
    return authenticated;
  }, []);

  const register = React.useCallback(async (payload: RegisterRequest) => {
    return apiClient.register(payload);
  }, []);

  const logout = React.useCallback(async () => {
    try {
      await apiClient.logout();
    } finally {
      setUser(null);
      router.replace("/login");
    }
  }, [router]);

  const updateProfile = React.useCallback(async (payload: UpdateProfileRequest) => {
    const updated = await apiClient.updateProfile(payload);
    setUser(updated);
    return updated;
  }, []);

  const uploadProfilePhoto = React.useCallback(async (file: File) => {
    const updated = await apiClient.uploadProfilePhoto(file);
    setUser(updated);
    return updated;
  }, []);

  const deleteProfilePhoto = React.useCallback(async () => {
    const updated = await apiClient.deleteProfilePhoto();
    setUser(updated);
    return updated;
  }, []);

  const value = React.useMemo(
    () => ({
      user,
      loading,
      login,
      register,
      logout,
      refreshUser,
      updateProfile,
      uploadProfilePhoto,
      deleteProfilePhoto,
    }),
    [user, loading, login, register, logout, refreshUser, updateProfile, uploadProfilePhoto, deleteProfilePhoto]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
