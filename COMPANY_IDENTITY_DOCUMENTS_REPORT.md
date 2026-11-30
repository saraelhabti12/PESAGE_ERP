# PESAGE 2000 — Identité officielle & documents imprimables

Date : 30/11/2026 — Périmètre : frontend React/TypeScript uniquement.

## 1. Fichiers créés

| Fichier | Rôle |
|---|---|
| `apps/frontend/src/config/companyProfile.ts` | Source unique `COMPANY_PROFILE` (identité, adresse, contacts, légal, banque, logo) + helpers `companyDisplayName()`, `companyCapitalMention()`, `companyFullAddress()`, `signatoryLabel()`, `documentTitlePrefix()` |
| `apps/frontend/src/components/print/AdditionalPrintDocuments.tsx` | Nouveaux modèles A4 : bon de commande fournisseur, reçu client/fournisseur, bon de mouvement, bon de transfert, fiche d'inventaire, relevé de compte |
| `apps/frontend/src/components/print/accountStatement.ts` | Préparation des lignes du relevé à partir des montants déjà enregistrés (aucune nouvelle règle comptable) |
| `apps/frontend/src/components/print/PrintLaunchers.tsx` | Boutons d'impression réutilisables (lecture seule, GET sur endpoints existants) |
| `apps/frontend/tests/printDocuments.test.tsx` | 36 tests identité / métier / relevé |
| `apps/frontend/scripts/run-print-tests.mjs` | Lanceur des tests (réutilise l'esbuild de Vite, aucune dépendance ajoutée) |

## 2. Fichiers modifiés

- `src/components/common/DocumentPrintTemplate.tsx` — `DocumentHeader`, `DocumentFooter`, `SignaturesBlock` (+ `SignatureDateLine`), libellés de signature, avis réglementaire de l'intervention. `PartnerInfoBlock` et `TotalsBlock` inchangés.
- `src/components/common/DocumentPreviewModal.tsx` — préfixe du titre / nom PDF depuis le profil.
- `src/pages/PurchasesPage.tsx`, `PartnerDetailPage.tsx`, `InvoiceDetailPage.tsx`, `StockPage.tsx`, `StockMovementsPage.tsx`, `StockTransfersPage.tsx`, `InventoryDetailPage.tsx` — ajout des actions d'impression uniquement.
- `apps/frontend/package.json` — ajout du script `test:print` (aucune dépendance).

## 3. Documents existants corrigés (9)

Devis commercial, bon de commande vente, bon de livraison, facture de vente, avoir client, facture d'achat, avoir fournisseur, bon de réception fournisseur, rapport d'intervention & contrôle technique.

Tous affichent : « PESAGE 2000, SARL », « SARL au Capital 1 000 000,00 MAD », l'adresse de Tanger, téléphone, fax, email, site, ICE, IF, Patente, RC, CNSS, BMCI Tanger et le RIB. La ligne d'activité a été supprimée. La date de signature est vide (saisie manuscrite).

## 4. Nouveaux modèles

| Identifiant | Modèle |
|---|---|
| `purchase_order` | Bon de commande fournisseur |
| `payment_receipt` | Reçu d'encaissement client / reçu de paiement fournisseur |
| `stock_documents` | Bon de mouvement de stock, bon de transfert inter-dépôts, fiche d'inventaire |
| `account_statement` | Relevé de compte client |

## 5. Accès dans l'ERP

| Page | Impression |
|---|---|
| Achats (`PurchasesPage`) | Icône imprimante sur chaque commande + bouton dans la fiche détail |
| Fiche partenaire → onglets Paiements / Paiements fournisseur | Icône « Reçu » sur chaque règlement |
| Détail facture (`InvoiceDetailPage`) → historique des paiements | Icône reçu (client ou fournisseur selon le type de facture) |
| Fiche partenaire (client) → en-tête | Bouton « Relevé de compte » (choix de la période) |
| Stock (`StockPage`) | Icône imprimante par ligne → choix d'un mouvement (si droit `stock_movements.view`) |
| Mouvements de stock (`StockMovementsPage`) | Colonne « Bon » sur chaque mouvement |
| Transferts (`StockTransfersPage`) | « Imprimer le bon de transfert » après un transfert réussi |
| Inventaire (`InventoryDetailPage`) | Bouton « Fiche d'inventaire » |

## 6. Tests

`cd apps/frontend && pnpm run test:print` → **38/38 réussis**. Les tests échouent volontairement sur l'ancien modèle (contrôle effectué).

Contrôle complémentaire (hors livraison) : pour les 9 documents existants, le contenu métier rendu (titre, référence, dates, partenaire, lignes, remises, HT/TVA/TTC, réglé/reste) est identique caractère par caractère avant/après.

Aperçus A4 (Chromium, impression PDF) : en-tête lisible, pied de page sans chevauchement, banque/RIB visibles, aucune page supplémentaire par rapport à l'ancien modèle (parfois une de moins).

## 7. Build

`tsc --noEmit` (TypeScript 5.7.3, strict) : OK. Bundle de production : OK.

## 8–10. Confirmations

- Aucune base de données modifiée ; aucun script de démo/QA lancé.
- Aucune migration créée ; aucun modèle SQLAlchemy ni schéma modifié.
- Aucun fichier backend, `.env`, Docker ou licensing modifié. Le Licensing Platform et `LICENSING_COMPANY_CODE` sont intacts.

## 11. Limitations

- **Relevé de compte** : le solde initial n'existe pas dans l'ERP → affiché « Non disponible ». Le relevé montre des débits/crédits et des totaux de période ; le « solde restant dû à ce jour » est celui déjà calculé par l'ERP (factures non annulées − montants réglés, toutes périodes, sans déduction des avoirs). Pas de solde courant ligne par ligne pour ne pas créer de logique comptable. Factures brouillon/annulées et avoirs non validés exclus. Au-delà de 500 documents par liste, un avertissement « peut être incomplet » s'affiche.
- **Montant en lettres** : non affiché (aucune fonction fiable existante).
- **Bons de mouvement/transfert** : les mouvements n'ont pas de numéro de document ; la référence affichée est l'identifiant du mouvement (« N° 345 »). Le bon de transfert est imprimable juste après le transfert ; un transfert passé s'imprime via ses deux mouvements (sortie/entrée) depuis la page Mouvements.
- **Fiche d'inventaire** : les quantités comptées et écarts ne sont imprimés que pour une session clôturée ; sinon les cases restent vides pour le comptage manuel.
- **Mention du capital** : présente dans l'en-tête et le pied de page de chaque document ; sur un document de plusieurs pages, elle n'est pas répétée en bas de chaque feuille (pas de pied de page courant).
- **Exports Excel backend** : non modifiés, comme demandé.

## 12. Intégration dans l'ERP complet (30/11/2026)

- Base : `PESAGE-ERP-WITH-LICENSING-R2.zip` (999 fichiers), extrait dans une copie de travail séparée ; l'original n'a pas été modifié.
- Les 9 fichiers existants concernés étaient identiques à la version de référence du correctif : le correctif s'est appliqué sans conflit ni décalage.
- Seuls des fichiers de `apps/frontend` diffèrent de l'original (+ ce rapport). Backend, base, migrations, `.env.example`, Docker et licensing : identiques octet pour octet.

### Corrections apportées pendant l'intégration (constatées sur les vraies réponses API)

- **Bon de transfert** : l'endpoint `POST /api/v1/stock/transfers` ne renvoie ni l'article, ni la quantité, ni les numéros de mouvement. Le bon utilise désormais les valeurs soumises dans le formulaire, et retrouve les deux mouvements créés (lecture seule) ; si la correspondance n'est pas certaine, aucun numéro n'est affiché.
- **Bon de mouvement** : l'API ne renvoie pas le stock avant/après ; ces colonnes ne s'affichent que si les valeurs existent.
- 2 tests ajoutés pour ces cas (38 au total).

### Vérifications sur l'application complète (base SQLite temporaire, jamais PostgreSQL)

- Parcours des 39 routes de l'ERP avant/après : mêmes redirections, mêmes droits, aucune erreur API, 0 erreur console. Seule différence : la colonne « Bon » de la page Mouvements.
- Comparaison pixel avant/après : Dashboard, Clients, Factures vente, Maintenance identiques ; Achats, Stock, fiche partenaire ne diffèrent que par les nouveaux boutons.
- Clic réel sur chaque nouvelle action (Achats, facture client, facture fournisseur, relevé, onglet paiements, Mouvements, Stock, inventaire, transfert) : aperçu A4 affiché avec l'identité officielle, le capital, BMCI et le RIB ; aucune valeur « undefined/NaN/null » ; 0 erreur console.

### Anomalie existante non corrigée (hors périmètre)

- Page Transferts : le message de succès existant affiche « undefined U transférés » car il lit `quantity_transferred`, absent de la réponse API. Non modifié pour ne pas toucher au comportement existant ; correction d'une ligne possible sur demande.
