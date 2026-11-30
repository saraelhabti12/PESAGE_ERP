import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { LicenseStatus } from '@/types/license';

/**
 * Licensing status shown in the UI. It only drives presentation (redirect to the
 * activation page, banners): every restriction is enforced by the ERP backend.
 */
interface LicenseContextType {
  status: LicenseStatus | null;
  loading: boolean;
  refresh: () => Promise<void>;
}

const LicenseContext = createContext<LicenseContextType | undefined>(undefined);
const POLL_MS = 5 * 60 * 1000;

export const LicenseProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [status, setStatus] = useState<LicenseStatus | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const res = await api.get<LicenseStatus>('/api/v1/license/status');
      setStatus(res.data);
    } catch {
      // Backend unreachable: keep the last known status (the backend still enforces).
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(refresh, POLL_MS);
    return () => window.clearInterval(timer);
  }, [refresh, isAuthenticated]);

  return <LicenseContext.Provider value={{ status, loading, refresh }}>{children}</LicenseContext.Provider>;
};

export const useLicense = (): LicenseContextType => {
  const ctx = useContext(LicenseContext);
  if (!ctx) throw new Error('useLicense must be used within a LicenseProvider');
  return ctx;
};

/** Whole days left before a date (null when unknown). */
export const daysUntil = (iso: string | null | undefined): number | null => {
  if (!iso) return null;
  const ms = new Date(iso).getTime() - Date.now();
  return Math.ceil(ms / 86_400_000);
};

export const formatLicenseDate = (iso: string | null | undefined): string => {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
};
