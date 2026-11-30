import React, { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import {
  KeyRound,
  Loader2,
  ShieldCheck,
  CheckCircle2,
  Server,
  LogOut,
  Hourglass,
  LifeBuoy,
  ArrowRight,
  AlertTriangle,
} from 'lucide-react';
import { api, getApiErrorMessage } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { formatLicenseDate, useLicense } from '@/context/LicenseContext';
import { BrandLogo } from '@/components/layout/BrandLogo';
import { LicenseDetails, LICENSE_STATUS_LABELS, LICENSE_TYPE_LABELS } from '@/types/license';

const inputCls =
  'w-full px-4 py-2.5 bg-app-surface-subtle border border-app-border rounded-xl text-app-text text-sm focus:outline-none focus:border-pesage-blue focus:ring-2 focus:ring-pesage-blue/20 transition-all placeholder:text-app-text-muted';

/**
 * Standalone activation page (outside the app shell) shown while the installation has no
 * valid license. The license key is sent to the ERP backend only; the backend talks to the
 * Licensing Authority and verifies the signed token locally.
 */
export const LicenseActivationPage: React.FC = () => {
  const { user, logout, can } = useAuth();
  const { status, refresh } = useLicense();
  const navigate = useNavigate();
  const isAdmin = can(['settings.manage']);

  const [licenseKey, setLicenseKey] = useState('');
  const [busy, setBusy] = useState<'key' | 'trial' | null>(null);
  const [error, setError] = useState<{ message: string; reason?: string } | null>(null);
  const [activated, setActivated] = useState<LicenseDetails | null>(null);
  const [showTrial, setShowTrial] = useState(false);
  const [trialCompany, setTrialCompany] = useState('');

  // Licensing disabled (development) or already operating: nothing to activate here.
  if (!activated && status && (!status.licensing_enabled || status.mode === 'FULL')) {
    return <Navigate to="/dashboard" replace />;
  }

  const submit = async (kind: 'key' | 'trial') => {
    setBusy(kind);
    setError(null);
    try {
      const res =
        kind === 'key'
          ? await api.post<LicenseDetails>('/api/v1/license/activate', { license_key: licenseKey.trim() })
          : await api.post<LicenseDetails>('/api/v1/license/trial', { company_name: trialCompany.trim() });
      setActivated(res.data);
      setLicenseKey('');
      await refresh();
    } catch (err: any) {
      const reason = err?.response?.data?.error?.details?.reason;
      setError({ message: getApiErrorMessage(err, "L'activation a échoué."), reason });
    } finally {
      setBusy(null);
    }
  };

  const shell = (children: React.ReactNode) => (
    <div className="min-h-screen bg-app-bg text-app-text flex flex-col items-center justify-center p-4 relative overflow-hidden">
      <div className="absolute -top-40 -right-40 w-96 h-96 bg-pesage-blue/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-pesage-orange/10 rounded-full blur-3xl pointer-events-none" />
      <div className="w-full max-w-lg space-y-6 relative z-10">
        <div className="text-center space-y-2">
          <BrandLogo variant="full" className="h-12 w-auto max-w-full mx-auto" />
          <p className="text-xs font-bold text-pesage-orange tracking-wider uppercase">Activation de la licence</p>
        </div>
        {children}
        <div className="flex items-center justify-between text-[11px] text-app-text-muted px-1">
          <span>
            Connecté : <strong className="text-app-text-secondary">{user?.email}</strong>
          </span>
          <button onClick={logout} className="flex items-center gap-1 hover:text-rose-600 transition-colors">
            <LogOut className="w-3.5 h-3.5" /> Déconnexion
          </button>
        </div>
      </div>
    </div>
  );

  // ---------------------------------------------------------------- success
  if (activated) {
    const rows: [string, React.ReactNode][] = [
      ['Client', activated.customer || '—'],
      ['Type de licence', LICENSE_TYPE_LABELS[activated.license_type || ''] || activated.license_type || '—'],
      ['Statut', LICENSE_STATUS_LABELS[activated.license_status || ''] || activated.license_status || '—'],
      ['Expiration du contrat', formatLicenseDate(activated.expires_at)],
      ['Installations autorisées', activated.max_installations ?? '—'],
      ['Validité hors ligne jusqu’au', formatLicenseDate(activated.lease_until)],
    ];
    return shell(
      <div className="bg-app-surface p-8 rounded-3xl border border-app-border shadow-xl space-y-6" data-testid="activation-success">
        <div className="text-center space-y-2">
          <div className="mx-auto w-12 h-12 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
            <CheckCircle2 className="w-7 h-7" />
          </div>
          <h2 className="text-lg font-bold">Licence activée avec succès</h2>
          <p className="text-xs text-app-text-muted">
            La licence a été vérifiée localement grâce à la signature de l’autorité PESAGE.
          </p>
        </div>
        <dl className="divide-y divide-app-border rounded-2xl border border-app-border overflow-hidden text-xs">
          {rows.map(([k, v]) => (
            <div key={k} className="flex justify-between gap-4 px-4 py-2.5 bg-app-surface-subtle/40">
              <dt className="text-app-text-muted">{k}</dt>
              <dd className="font-semibold text-right">{v}</dd>
            </div>
          ))}
        </dl>
        <button
          onClick={() => navigate('/dashboard', { replace: true })}
          className="w-full py-3 rounded-xl bg-pesage-blue hover:bg-pesage-blue-dark text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md shadow-pesage-blue/25"
        >
          Accéder au tableau de bord <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    );
  }

  // ---------------------------------------------------------------- not activated / invalid
  const blockedByConfig =
    !!status && !status.activated && status.reason !== 'NOT_ACTIVATED' && status.mode === 'UNLICENSED';

  return shell(
    <div className="bg-app-surface p-8 rounded-3xl border border-app-border shadow-xl space-y-6" data-testid="activation-page">
      <div className="space-y-1 text-center">
        <h2 className="text-lg font-bold">
          {status?.activated ? 'Saisir une nouvelle clé de licence' : 'Cette installation n’est pas activée'}
        </h2>
        <p className="text-xs text-app-text-muted">
          {status?.activated
            ? 'La licence actuelle ne permet plus de modifier les données. Une nouvelle clé rétablit le fonctionnement complet.'
            : 'Une licence PESAGE valide est nécessaire pour utiliser l’ERP sur ce serveur.'}
        </p>
      </div>

      {/* Installation status */}
      <div className="flex items-start gap-3 p-3.5 rounded-xl bg-app-surface-subtle border border-app-border text-xs" data-testid="installation-status">
        <Server className="w-4 h-4 mt-0.5 text-pesage-blue dark:text-blue-400 shrink-0" />
        <div className="space-y-0.5 min-w-0">
          <p className="font-semibold">État de l’installation</p>
          <p className="text-app-text-muted">{status ? status.message : 'Vérification en cours…'}</p>
          {status?.reason && status.reason !== 'NOT_ACTIVATED' && (
            <p className="font-mono text-[10px] text-app-text-muted">Code : {status.reason}</p>
          )}
        </div>
      </div>

      {error && (
        <div role="alert" className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-medium space-y-1" data-testid="activation-error">
          <p className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" /> <span>{error.message}</span>
          </p>
          {error.reason && <p className="font-mono text-[10px] opacity-80">Code : {error.reason}</p>}
        </div>
      )}

      {!isAdmin ? (
        <p className="text-xs text-center text-app-text-secondary p-4 rounded-xl border border-dashed border-app-border">
          Seul un administrateur peut activer la licence. Contactez votre administrateur ERP.
        </p>
      ) : blockedByConfig ? (
        <p className="text-xs text-center text-app-text-secondary p-4 rounded-xl border border-dashed border-amber-300 dark:border-amber-800">
          L’activation est impossible tant que ce problème de configuration du serveur n’est pas corrigé
          (voir LICENSING_SETUP_GUIDE.md).
        </p>
      ) : (
        <>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submit('key');
            }}
            className="space-y-3"
          >
            <label className="text-xs font-semibold block" htmlFor="license-key">
              Clé de licence *
            </label>
            <div className="relative">
              <KeyRound className="w-4 h-4 absolute left-3.5 top-3 text-app-text-muted" />
              <input
                id="license-key"
                required
                minLength={10}
                maxLength={64}
                autoComplete="off"
                spellCheck={false}
                placeholder="PESAGE-XXXX-XXXX-XXXX-XXXX"
                value={licenseKey}
                onChange={(e) => setLicenseKey(e.target.value.toUpperCase())}
                className={`${inputCls} pl-10 font-mono tracking-wider`}
              />
            </div>
            <button
              type="submit"
              disabled={busy !== null || licenseKey.trim().length < 10}
              className="w-full py-3 rounded-xl bg-pesage-blue hover:bg-pesage-blue-dark text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md shadow-pesage-blue/25 disabled:opacity-50"
            >
              {busy === 'key' ? <Loader2 className="w-4 h-4 animate-spin" /> : <ShieldCheck className="w-4 h-4" />}
              {busy === 'key' ? 'Activation en cours…' : 'Activer la licence'}
            </button>
          </form>

          <div className="border-t border-app-border pt-4 space-y-3">
            {!showTrial ? (
              <button
                onClick={() => setShowTrial(true)}
                className="text-xs text-pesage-blue dark:text-blue-400 hover:underline font-semibold flex items-center gap-1.5"
              >
                <Hourglass className="w-3.5 h-3.5" /> Démarrer une période d’essai (une seule fois par serveur)
              </button>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  submit('trial');
                }}
                className="space-y-2"
              >
                <label className="text-xs font-semibold block" htmlFor="trial-company">
                  Raison sociale de l’entreprise *
                </label>
                <input
                  id="trial-company"
                  required
                  minLength={2}
                  maxLength={255}
                  value={trialCompany}
                  onChange={(e) => setTrialCompany(e.target.value)}
                  className={inputCls}
                />
                <button
                  type="submit"
                  disabled={busy !== null || trialCompany.trim().length < 2}
                  className="w-full py-2.5 rounded-xl border border-pesage-blue text-pesage-blue dark:text-blue-400 dark:border-blue-400 font-bold text-xs flex items-center justify-center gap-2 disabled:opacity-50"
                >
                  {busy === 'trial' && <Loader2 className="w-4 h-4 animate-spin" />}
                  Démarrer l’essai
                </button>
              </form>
            )}
          </div>
        </>
      )}

      {status?.support_contact && (
        <p className="flex items-center justify-center gap-1.5 text-[11px] text-app-text-muted">
          <LifeBuoy className="w-3.5 h-3.5" /> Assistance : {status.support_contact}
        </p>
      )}
    </div>
  );
};
