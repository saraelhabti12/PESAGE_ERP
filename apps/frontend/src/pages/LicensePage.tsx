import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BadgeCheck, RefreshCw, Upload, KeyRound, Loader2, Server, Clock, ShieldCheck, Info } from 'lucide-react';
import { api, getApiErrorMessage } from '@/lib/api';
import { useNotification } from '@/context/NotificationContext';
import { daysUntil, formatLicenseDate, useLicense } from '@/context/LicenseContext';
import { LicenseDetails, LICENSE_MODE_LABELS, LICENSE_STATUS_LABELS, LICENSE_TYPE_LABELS } from '@/types/license';

const MODE_STYLES: Record<string, string> = {
  FULL: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  READ_ONLY: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/30',
  UNLICENSED: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/30',
};

const ATTEMPT_LABELS: Record<string, string> = {
  LEASE_EXTENDED: 'Validation réussie',
  ACTIVATION_LEASE_EXTENDED: 'Activation réussie',
  TRIAL_LEASE_EXTENDED: 'Essai activé',
  STATUS_CHANGE_APPLIED: 'Changement de statut appliqué',
  IGNORED_STALE_RESPONSE: 'Licence déjà à jour',
  NETWORK_UNREACHABLE: 'Serveur de licences injoignable',
  REJECTED_UNTRUSTED_RESPONSE: 'Réponse refusée (signature non valide)',
  OFFLINE_BUNDLE_IMPORTED: 'Fichier hors ligne importé',
};

const Row: React.FC<{ label: string; children: React.ReactNode; mono?: boolean }> = ({ label, children, mono }) => (
  <div className="flex flex-col sm:flex-row sm:justify-between gap-1 sm:gap-4 px-4 py-2.5">
    <dt className="text-app-text-muted text-xs">{label}</dt>
    <dd className={`text-xs font-semibold text-app-text-primary sm:text-right break-all ${mono ? 'font-mono font-normal' : ''}`}>{children}</dd>
  </div>
);

/** License management (administrators: `settings.manage`). Never displays the token or the key. */
export const LicensePage: React.FC = () => {
  const [details, setDetails] = useState<LicenseDetails | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<'validate' | 'bundle' | null>(null);
  const { showSuccess, showError, showInfo } = useNotification();
  const { refresh } = useLicense();
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      const res = await api.get<LicenseDetails>('/api/v1/license/details');
      setDetails(res.data);
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de charger les informations de licence.'));
    } finally {
      setLoading(false);
    }
  }, [showError]);

  useEffect(() => {
    load();
  }, [load]);

  const validateNow = async () => {
    setBusy('validate');
    try {
      const res = await api.post<{ result: { action: string; message: string }; status: LicenseDetails }>('/api/v1/license/validate');
      setDetails(res.data.status);
      const action = res.data.result.action;
      if (action === 'KEPT_EXISTING_LEASE') showInfo(res.data.result.message || 'Serveur de licences injoignable : la licence actuelle reste valable.');
      else if (action === 'REJECTED_UNTRUSTED_RESPONSE') showError('Réponse du serveur de licences refusée (signature non valide).');
      else showSuccess('Vérification de la licence effectuée.');
      await refresh();
    } catch (err) {
      showError(getApiErrorMessage(err, 'La vérification a échoué.'));
    } finally {
      setBusy(null);
    }
  };

  const importBundle = async (file: File) => {
    setBusy('bundle');
    try {
      const text = (await file.text()).trim();
      const res = await api.post<LicenseDetails>('/api/v1/license/offline-bundle', { bundle: text });
      setDetails(res.data);
      showSuccess('Fichier de licence hors ligne importé.');
      await refresh();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Fichier de licence refusé.'));
    } finally {
      setBusy(null);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24 text-app-text-muted text-xs gap-2">
        <Loader2 className="w-4 h-4 animate-spin" /> Chargement…
      </div>
    );
  }
  if (!details) return null;

  const leaseDays = daysUntil(details.lease_until);
  const typeLabel = LICENSE_TYPE_LABELS[details.license_type || ''] || details.license_type || '—';
  const statusLabel = LICENSE_STATUS_LABELS[details.license_status || ''] || details.license_status || '—';

  return (
    <div className="space-y-6 max-w-5xl" data-testid="license-page">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-pesage-blue/10 text-pesage-blue dark:text-blue-400">
            <BadgeCheck className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-app-text-primary">Licence</h1>
            <p className="text-xs text-app-text-muted">Licence PESAGE de ce serveur ERP (vérifiée localement par signature).</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={validateNow} disabled={busy !== null || !details.activated} className="btn-secondary px-3 py-2 text-xs flex items-center gap-1.5 disabled:opacity-50">
            {busy === 'validate' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            Vérifier maintenant
          </button>
          <button onClick={() => fileRef.current?.click()} disabled={busy !== null} className="btn-secondary px-3 py-2 text-xs flex items-center gap-1.5 disabled:opacity-50">
            {busy === 'bundle' ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
            Importer un fichier hors ligne (.peslic)
          </button>
          <input ref={fileRef} type="file" accept=".peslic,.txt" className="hidden" onChange={(e) => e.target.files?.[0] && importBundle(e.target.files[0])} />
          {details.mode !== 'FULL' && (
            <button onClick={() => navigate('/activation')} className="btn-primary px-3 py-2 text-xs flex items-center gap-1.5">
              <KeyRound className="w-3.5 h-3.5" /> Saisir une clé de licence
            </button>
          )}
        </div>
      </div>

      {/* Status summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className={`p-4 rounded-2xl border ${MODE_STYLES[details.mode]} space-y-1`} data-testid="license-mode">
          <span className="text-[11px] font-medium opacity-80">État</span>
          <p className="text-base font-bold">{LICENSE_MODE_LABELS[details.mode]}</p>
          <p className="text-[11px] leading-snug">{details.message}</p>
        </div>
        <div className="p-4 rounded-2xl border border-app-border bg-app-surface space-y-1">
          <span className="text-[11px] font-medium text-app-text-muted">Statut / type</span>
          <p className="text-base font-bold text-app-text-primary">{statusLabel}</p>
          <p className="text-[11px] text-app-text-secondary">{typeLabel}</p>
        </div>
        <div className="p-4 rounded-2xl border border-app-border bg-app-surface space-y-1">
          <span className="text-[11px] font-medium text-app-text-muted">Expiration du contrat</span>
          <p className="text-base font-bold text-app-text-primary">{formatLicenseDate(details.expires_at)}</p>
        </div>
        <div className="p-4 rounded-2xl border border-app-border bg-app-surface space-y-1">
          <span className="text-[11px] font-medium text-app-text-muted">Validité hors ligne (bail)</span>
          <p className="text-base font-bold text-app-text-primary">{formatLicenseDate(details.lease_until)}</p>
          {leaseDays !== null && details.mode === 'FULL' && (
            <p className="text-[11px] text-app-text-secondary">{Math.max(leaseDays, 0)} jour(s) sans connexion autorisés</p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="rounded-2xl border border-app-border bg-app-surface overflow-hidden">
          <h2 className="px-4 py-3 border-b border-app-border text-xs font-bold uppercase tracking-wider flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-pesage-orange" /> Licence
          </h2>
          <dl className="divide-y divide-app-border">
            <Row label="Client">{details.customer || '—'}</Row>
            <Row label="Code société (licence)">{details.company_code || '—'}</Row>
            {details.ice_tax_id && <Row label="ICE">{details.ice_tax_id}</Row>}
            <Row label="Identifiant de licence" mono>{details.license_id || '—'}</Row>
            <Row label="Installations autorisées (sièges)">{details.max_installations ?? '—'}</Row>
            <Row label="Émis le">{formatLicenseDate(details.issued_at)}</Row>
            <Row label="Version du jeton">{details.token_version ?? '—'}</Row>
            <Row label="Fichier hors ligne">{details.offline_bundle ? 'Oui' : 'Non'}</Row>
          </dl>
        </section>

        <section className="rounded-2xl border border-app-border bg-app-surface overflow-hidden">
          <h2 className="px-4 py-3 border-b border-app-border text-xs font-bold uppercase tracking-wider flex items-center gap-2">
            <Server className="w-4 h-4 text-pesage-orange" /> Installation
          </h2>
          <dl className="divide-y divide-app-border">
            <Row label="Identifiant d’installation" mono>{details.installation_id || '—'}</Row>
            <Row label="Code société configuré">{details.configured_company_code || details.configured_ice_tax_id || '—'}</Row>
            <Row label="Dernière validation réussie">{formatLicenseDate(details.last_validated_at)}</Row>
            <Row label="Dernière tentative">
              {formatLicenseDate(details.last_attempt_at)}
              {details.last_attempt_result && (
                <span className="block font-normal text-app-text-muted">
                  {ATTEMPT_LABELS[details.last_attempt_result] || details.last_attempt_result}
                </span>
              )}
            </Row>
            <Row label="Serveur de licences" mono>{details.authority_url || '—'}</Row>
            <Row label="Clés publiques épinglées" mono>
              {details.trusted_keys.length
                ? details.trusted_keys.map((k) => (
                    <span key={k.kid} className="block">
                      {k.kid} · {k.fingerprint_sha256.slice(0, 16)}…
                    </span>
                  ))
                : '—'}
            </Row>
          </dl>
        </section>
      </div>

      <div className="flex items-start gap-2 p-3.5 rounded-xl bg-app-surface-subtle border border-app-border text-[11px] text-app-text-secondary">
        <Info className="w-4 h-4 shrink-0 text-pesage-blue dark:text-blue-400" />
        <p>
          La licence est revalidée automatiquement toutes les 24 h. Sans connexion, l’ERP reste pleinement opérationnel
          jusqu’à la fin du bail (7 jours maximum), puis passe en lecture seule. Le transfert vers un autre serveur se fait
          auprès de l’éditeur PESAGE.
          <Clock className="inline w-3 h-3 ml-1" />
        </p>
      </div>
    </div>
  );
};
