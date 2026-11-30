import React, { createContext, useContext, useEffect, useState, useCallback, useMemo } from 'react';
import { api } from '@/lib/api';
import { User, TokenResponse, AuthState } from '@/types/auth';
import {
  PermissionSnapshot,
  canAccessPath,
  getPermissionSnapshot,
  hasAnyPermission,
} from '@/lib/permissions';

interface AuthContextType extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  /** Effective permissions of the authenticated user (derived from /auth/me roles). */
  permissions: PermissionSnapshot;
  /** True if the user is ADMIN or holds at least one of the given permission codes. */
  can: (anyOf: readonly string[]) => boolean;
  /** True if the user may open the given application path. */
  canAccess: (pathname: string) => boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const clearAuth = useCallback(() => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    setUser(null);
    setIsAuthenticated(false);
  }, []);

  const fetchCurrentUser = useCallback(async () => {
    const token = localStorage.getItem('access_token');
    const refreshToken = localStorage.getItem('refresh_token');
    if (!token && !refreshToken) {
      clearAuth();
      setIsLoading(false);
      return;
    }

    try {
      const response = await api.get<User>('/api/v1/auth/me');
      setUser(response.data);
      setIsAuthenticated(true);
    } catch {
      clearAuth();
    } finally {
      setIsLoading(false);
    }
  }, [clearAuth]);

  useEffect(() => {
    fetchCurrentUser();

    const handleUnauthorized = () => {
      clearAuth();
      setIsLoading(false);
    };

    window.addEventListener('auth:unauthorized', handleUnauthorized);
    return () => {
      window.removeEventListener('auth:unauthorized', handleUnauthorized);
    };
  }, [fetchCurrentUser, clearAuth]);

  const login = async (email: string, password: string) => {
    setIsLoading(true);
    try {
      const response = await api.post<TokenResponse>('/api/v1/auth/login', {
        email,
        password,
      });

      const { access_token, refresh_token } = response.data;
      localStorage.setItem('access_token', access_token);
      localStorage.setItem('refresh_token', refresh_token);

      const meResponse = await api.get<User>('/api/v1/auth/me', {
        headers: {
          Authorization: `Bearer ${access_token}`,
        },
      });
      setUser(meResponse.data);
      setIsAuthenticated(true);
    } catch (error) {
      clearAuth();
      throw error;
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    setIsLoading(true);
    const refreshToken = localStorage.getItem('refresh_token');
    try {
      if (refreshToken) {
        await api.post('/api/v1/auth/logout', { refresh_token: refreshToken });
      }
    } catch {
      // Ignore logout request errors and proceed with client state cleanup
    } finally {
      clearAuth();
      setIsLoading(false);
    }
  };

  const permissions = useMemo(() => getPermissionSnapshot(user), [user]);
  const can = useCallback((anyOf: readonly string[]) => hasAnyPermission(permissions, anyOf), [permissions]);
  const canAccess = useCallback((pathname: string) => canAccessPath(permissions, pathname), [permissions]);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated,
        isLoading,
        login,
        logout,
        refreshUser: fetchCurrentUser,
        permissions,
        can,
        canAccess,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
