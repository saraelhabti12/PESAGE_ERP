/**
 * PESAGE 2000 — Profil société officiel (source unique de vérité).
 *
 * Toutes les informations de la société émettrice affichées sur les documents
 * imprimables (en-tête, pied de page, signatures, aperçu PDF) DOIVENT provenir
 * de ce fichier. Ne jamais recopier ces valeurs en dur dans un composant.
 *
 * Ce profil concerne uniquement la société émettrice. Les informations des
 * clients et fournisseurs restent dynamiques (voir PartnerInfoBlock).
 *
 * Il est indépendant de la configuration du licensing (LICENSING_COMPANY_CODE).
 */

export interface CompanyProfile {
  readonly identity: {
    readonly name: string;
    readonly legalForm: string;
    readonly capital: string;
  };
  readonly address: {
    readonly street: string;
    readonly building: string;
    readonly postalCode: string;
    readonly city: string;
  };
  readonly contacts: {
    readonly phone: string;
    readonly fax: string;
    readonly email: string;
    readonly website: string;
  };
  readonly legal: {
    readonly ice: string;
    readonly if: string;
    readonly patente: string;
    readonly rc: string;
    readonly cnss: string;
  };
  readonly bank: {
    readonly name: string;
    readonly rib: string;
  };
  readonly logo: {
    readonly path: string;
    readonly alt: string;
  };
}

export const COMPANY_PROFILE: CompanyProfile = Object.freeze({
  identity: Object.freeze({
    name: 'PESAGE 2000',
    legalForm: 'SARL',
    capital: '1 000 000,00 MAD',
  }),
  address: Object.freeze({
    street: 'Ang Rue Abi Jarir Tabari & Avenue Driss 1er',
    building: 'Résidence El Khair B',
    postalCode: '90 000',
    city: 'Tanger',
  }),
  contacts: Object.freeze({
    phone: '05 39 342 542',
    fax: '05 39 342 663',
    email: 'info@pesage-2000.ma',
    website: 'www.pesage-2000.ma',
  }),
  legal: Object.freeze({
    ice: '001535263000073',
    if: '045 204 95',
    patente: '50422063',
    rc: 'Tanger 20857',
    cnss: '6987773',
  }),
  bank: Object.freeze({
    name: 'BMCI Tanger',
    rib: '013 640 01063 001931 00151 92',
  }),
  logo: Object.freeze({
    path: '/branding/pesage-2000-logo.png',
    alt: 'PESAGE 2000',
  }),
});

/** « PESAGE 2000, SARL » */
export const companyDisplayName = (): string =>
  `${COMPANY_PROFILE.identity.name}, ${COMPANY_PROFILE.identity.legalForm}`;

/** « SARL au Capital 1 000 000,00 MAD » */
export const companyCapitalMention = (): string =>
  `${COMPANY_PROFILE.identity.legalForm} au Capital ${COMPANY_PROFILE.identity.capital}`;

/** « Ang Rue Abi Jarir Tabari & Avenue Driss 1er Résidence El Khair B - 90 000 Tanger » */
export const companyFullAddress = (): string => {
  const a = COMPANY_PROFILE.address;
  return `${a.street} ${a.building} - ${a.postalCode} ${a.city}`;
};

/**
 * Libellé de signature de la société émettrice.
 * signatoryLabel()               → « Pour PESAGE 2000, SARL »
 * signatoryLabel('Expédié par')  → « Expédié par PESAGE 2000, SARL »
 */
export const signatoryLabel = (prefix: string = 'Pour'): string =>
  `${prefix} ${companyDisplayName()}`;

/** Préfixe utilisé pour le titre de l'aperçu et le nom proposé du PDF. */
export const documentTitlePrefix = (): string => COMPANY_PROFILE.identity.name;
