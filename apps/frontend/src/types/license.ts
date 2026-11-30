/**
 * ERP licensing (PESAGE Licensing Platform R2) — shapes returned by /api/v1/license/*.
 * Modes come from the SDK (FULL | READ_ONLY | UNLICENSED); license_status from R2
 * signed tokens (ACTIVE | SUSPENDED | REVOKED | EXPIRED | DEACTIVATED); license_type
 * from R2 (TRIAL | COMMERCIAL | ENTERPRISE). The token itself is never sent to the browser.
 */
export type LicenseMode = 'FULL' | 'READ_ONLY' | 'UNLICENSED';

export interface LicenseStatus {
  licensing_enabled: boolean;
  mode: LicenseMode;
  reason: string;
  message: string;
  can_read: boolean;
  can_write: boolean;
  activated: boolean;
  license_status: 'ACTIVE' | 'SUSPENDED' | 'REVOKED' | 'EXPIRED' | 'DEACTIVATED' | null;
  license_type: 'TRIAL' | 'COMMERCIAL' | 'ENTERPRISE' | null;
  expires_at: string | null;
  lease_until: string | null;
  lease_seconds_left: number | null;
  offline_bundle: boolean;
  last_attempt_at: string | null;
  last_attempt_result: string | null;
  authority_unreachable: boolean;
  support_contact: string;
}

export interface LicenseDetails extends LicenseStatus {
  installation_id: string | null;
  installation_identity: string | null;
  license_id: string | null;
  customer: string | null;
  company_code: string | null;
  ice_tax_id: string | null;
  issued_at: string | null;
  token_version: number | null;
  token_kid: string | null;
  max_installations: number | null;
  features: Record<string, unknown>;
  last_validated_at: string | null;
  last_known_good_time: string | null;
  configured_company_code: string | null;
  configured_ice_tax_id: string | null;
  authority_url: string | null;
  trusted_keys: { kid: string; fingerprint_sha256: string }[];
  token_sha256_prefix: string | null;
}

export const LICENSE_TYPE_LABELS: Record<string, string> = {
  TRIAL: "Version d'essai",
  COMMERCIAL: 'Commerciale',
  ENTERPRISE: 'Entreprise',
};

export const LICENSE_STATUS_LABELS: Record<string, string> = {
  ACTIVE: 'Active',
  SUSPENDED: 'Suspendue',
  REVOKED: 'Révoquée',
  EXPIRED: 'Expirée',
  DEACTIVATED: 'Désactivée',
};

export const LICENSE_MODE_LABELS: Record<LicenseMode, string> = {
  FULL: 'Opérationnel',
  READ_ONLY: 'Lecture seule',
  UNLICENSED: 'Non activé',
};
