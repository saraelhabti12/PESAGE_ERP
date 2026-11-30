import React from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, WifiOff, Hourglass } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { daysUntil, formatLicenseDate, useLicense } from '@/context/LicenseContext';

/**
 * Licensing banners in the app shell:
 *  - READ_ONLY: data stays readable, creations/edits are disabled (enforced by the backend).
 *  - FULL but the authority is unreachable: the signed lease keeps running until lease_until (≤ 7 days).
 *  - Trial: remaining days of the evaluation.
 */
export const LicenseBanner: React.FC = () => {
  const { status } = useLicense();
  const { can } = useAuth();
  if (!status || !status.licensing_enabled) return null;
  const isAdmin = can(['settings.manage']);
  const manageLink = isAdmin ? (
    <Link to="/licence" className="font-semibold underline underline-offset-2 whitespace-nowrap">
      Gérer la licence
    </Link>
  ) : (
    <span className="whitespace-nowrap">Contactez votre administrateur.</span>
  );

  if (status.mode === 'READ_ONLY') {
    return (
      <div
        role="alert"
        data-testid="license-banner-readonly"
        className="shrink-0 px-4 md:px-8 py-2.5 text-xs flex flex-wrap items-center gap-x-3 gap-y-1 bg-amber-50 text-amber-900 border-b border-amber-200 dark:bg-amber-950/40 dark:text-amber-200 dark:border-amber-900"
      >
        <AlertTriangle className="w-4 h-4 shrink-0" />
        <span className="font-bold">Mode lecture seule.</span>
        <span>{status.message} Les données restent consultables ; les créations et modifications sont désactivées.</span>
        {manageLink}
      </div>
    );
  }

  if (status.mode !== 'FULL') return null;

  const leaseDays = daysUntil(status.lease_until);
  if (status.authority_unreachable && leaseDays !== null) {
    return (
      <div
        role="status"
        data-testid="license-banner-offline"
        className="shrink-0 px-4 md:px-8 py-2 text-xs flex flex-wrap items-center gap-x-3 gap-y-1 bg-sky-50 text-sky-900 border-b border-sky-200 dark:bg-sky-950/40 dark:text-sky-200 dark:border-sky-900"
      >
        <WifiOff className="w-4 h-4 shrink-0" />
        <span>
          Le serveur ERP fonctionne hors ligne. Rétablissez la connexion Internet d'ici{' '}
          <strong>{Math.max(leaseDays, 0)} jour{leaseDays > 1 ? 's' : ''}</strong> ({formatLicenseDate(status.lease_until)}) pour
          renouveler la licence.
        </span>
        {isAdmin && manageLink}
      </div>
    );
  }

  const trialDays = daysUntil(status.expires_at);
  if (status.license_type === 'TRIAL' && trialDays !== null) {
    return (
      <div
        role="status"
        data-testid="license-banner-trial"
        className="shrink-0 px-4 md:px-8 py-2 text-xs flex flex-wrap items-center gap-x-3 gap-y-1 bg-pesage-blue/[0.06] text-app-text-primary border-b border-app-border"
      >
        <Hourglass className="w-4 h-4 shrink-0 text-pesage-orange" />
        <span>
          Version d'essai : <strong>{Math.max(trialDays, 0)} jour{trialDays > 1 ? 's' : ''}</strong> restant
          {trialDays > 1 ? 's' : ''} (jusqu'au {formatLicenseDate(status.expires_at)}).
        </span>
        {isAdmin && manageLink}
      </div>
    );
  }
  return null;
};
