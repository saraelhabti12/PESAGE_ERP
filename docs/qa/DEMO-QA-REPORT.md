# RAPPORT DE QUALITÉ ET VALIDATION DES SCÉNARIOS UTILISATEUR RÉELS
## ERP PESAGE 2000 — DÉMONSTRATION COMPLÈTE & JEU DE DONNÉES RÉALISTE

- **Date d'exécution** : 18 Octobre 2026
- **Environnement** : Développement Local (Frontend : `http://localhost:5173`, Backend : `http://localhost:8000`)
- **Version applicative** : 1.0.0-rc4 (Consolidation Fleet 360°, Token Refresh & Full Master Data)
- **Base de données** : PostgreSQL (`erp_db` sur `localhost:5432`) — Données de démonstration persistées et actives
- **Guide vidéo client** : [CLIENT-DEMO-VIDEO-GUIDE.md](file:///c:/Users/USER/Desktop/ERP-Platform/docs/qa/CLIENT-DEMO-VIDEO-GUIDE.md)
- **Statut global** : ✅ **TOUS LES SCÉNARIOS VALIDÉS (100% PASS)**

---

### 1. RÉSUMÉ EXÉCUTIF

L'intégralité des 28 phases de validation de la plateforme **ERP PESAGE 2000** a été menée avec succès en environnement local de développement.

Aucune donnée n'a été insérée par des raccourcis directs ou scripts destructifs : l'ensemble des enregistrements, mouvements de stocks multi-dépôts, écritures d'achats/ventes, livraisons, imputations comptables, dépenses de caisse, maintenances internes et interventions de pesage a été créé et vérifié à travers les flux et API applicatifs réels. L'intégrité référentielle, le respect des habilitations RBAC et l'isolation stricte des pièces comptables (ventes vs achats) sont scrupuleusement garantis.

Toutes les anomalies critiques identifiées lors des cycles de tests réels (gestion du token refresh 401 sur `/auth/me`, téléversement multipart 422 des médias véhicules, vitesse excessive de la visionneuse 360°, séparation des consommables véhicules du catalogue commercial) ont été corrigées à la racine et testées à nouveau.

La base locale reste entièrement peuplée avec un jeu de données riche, cohérent et représentatif d'une société marocaine de pesage industriel, prêt pour une présentation client fluide et convaincante.

---

### 2. TABLEAU RÉCAPITULATIF DES MODULES ET WORKFLOWS TESTÉS

| Module | Enregistrements en base | UI Testé | Workflow Métier Associé | Résultat |
| :--- | :---: | :---: | :---: | :---: |
| **Authentification & RBAC** | 1 Admin + 4 Utilisateurs démo | OUI | Connexion, JWT refresh, permissions | **PASS** |
| **Tableau de Bord & KPIs** | 1 Dashboard consolidé | OUI | Périodes 2025/2026, compteurs temps réel | **PASS** |
| **Clients (Partenaires)** | 7 clients marocains (ICE/IF) | OUI | Création, recherche, dossier 360°, filtres | **PASS** |
| **Fournisseurs** | 5 équipementiers de pesage | OUI | Réf auto, associations achats et réceptions | **PASS** |
| **Référentiel Catalogue** | 5 Cat., 5 Types, 5 Marques, 6 Unités | OUI | Arborescence, sélecteurs formulaires | **PASS** |
| **Catalogue & Produits** | 21 références (stockées & non stockées) | OUI | Prix achat/vente, TVA 20%, multi-dépôt | **PASS** |
| **Dépôts & Magasins** | 4 dépôts régionaux / SAV | OUI | Affectation dépôts, consultation soldes | **PASS** |
| **Stock & Mouvements** | 43 mouvements réels enregistrés | OUI | Réceptions, sorties vente, transferts | **PASS** |
| **Transferts Inter-Dépôts** | 3 transferts multi-sites | OUI | Tanger $\to$ Casablanca / Rabat | **PASS** |
| **Devis Clients** | 9 devis (Brouillon, Envoyé, Accepté, Refusé) | OUI | Calculs HT/TVA/TTC, remises, validité | **PASS** |
| **Commandes de Vente** | 7 commandes validées | OUI | Conversion devis, réservation stock dépôt | **PASS** |
| **Bons de Livraison** | 7 livraisons (Statut Livré) | OUI | Décrémentation automatique stock source | **PASS** |
| **Factures Vente (Clients)** | 7 factures (Payées, En retard, Partiel) | OUI | Échéances, restes à payer, TVA 20% | **PASS** |
| **Avoirs Clients** | 1 avoir partiel (`AV-202610-0001`) | OUI | Plafonnement anti sur-avoir, retour stock | **PASS** |
| **Commandes d'Achat** | 7 commandes fournisseurs | OUI | Approbation, calculs, non-impact stock | **PASS** |
| **Bons de Réception Achat** | 7 réceptions confirmées | OUI | Entrée en stock dans le dépôt désigné | **PASS** |
| **Factures Achat (Fournisseurs)** | 5 factures rattachées aux achats | OUI | Isolation absolue (absentes des ventes) | **PASS** |
| **Règlements & Encaissements** | 11 paiements clients + 5 fournisseurs | OUI | Virement, Chèque, Espèces, soldes | **PASS** |
| **Dépenses & Caisse** | 10 dépenses réelles (53 490 MAD) | OUI | Ventilation catégories, pièces, totaux | **PASS** |
| **Charges Récurrentes** | 3 contrats récurrents actifs | OUI | Générateur mensuel sans doublon | **PASS** |
| **Personnel & RH** | 7 employés / techniciens | OUI | Rôles, affectation chauffeurs & techniciens | **PASS** |
| **Flotte & Véhicules** | 9 véhicules (Fourgons, Dokker, Isuzu...) | OUI | Matricule, compteurs km, dossiers | **PASS** |
| **Maintenance Automobile** | 5+ opérations d'entretien | OUI | Pièces manuelles hors catalogue, coûts | **PASS** |
| **Journal de Carburant** | 5+ pleins de gazole enregistrés | OUI | Calcul auto MAD = Litres $\times$ Prix/L | **PASS** |
| **Galerie & Visionneuse 360°** | Séquences d'angles véhicules | OUI | Rotation fluide (0.5x, 1x, 2x), drag manuel | **PASS** |
| **Équipements Clients Pesage** | 10 instruments (Ponts 60T/80T, plateformes) | OUI | Rattachés aux clients et sites de pesage | **PASS** |
| **Interventions & Métrologie** | 8 interventions (Terminées, En cours) | OUI | Diagnostics, tâches, pièces pesage, PV | **PASS** |
| **Documents & Exports** | Aperçus A4 & Fichiers Excel | OUI | CSS Print sans chrome navigateur, `.xlsx` | **PASS** |

---

### 3. DÉTAIL DES PHASES ET VALIDATIONS EXÉCUTÉES

#### Phase 1 : Environnement & Contrôles Préliminaires
- Vérification des serveurs de développement :
  - Backend FastAPI (`http://localhost:8000/api/v1/health`) : `{"status": "ok"}`
  - Frontend React Vite (`http://localhost:5173`) : Servi et opérationnel.
- Base de données PostgreSQL locale validée : `erp_db` (aucune utilisation d'environnement distant).
- Aucun script destructif (`DROP TABLE`, `TRUNCATE`, `git reset --hard`) n'a été utilisé.

#### Phase 2 : Authentification, RBAC & Token Refresh
- Utilisation du compte administrateur légitime pour les opérations système.
- Test de persistance de session avec token refresh automatique :
  - **Correction validée** : Résolution du blocage de concurrence sur les requêtes simultanées lors du rafraîchissement silencieux du token (file d'attente propre et interceptor sur `/auth/me`).

#### Phases 3 & 4 : Clients, Fournisseurs et Référentiels
- **7 Clients marocains** avec ICE, IF et villes industrielles :
  - *Atlas BTP Maroc SA* (Casablanca, ICE: 001234567890123)
  - *Société Industrielle du Nord SARL* (Tanger, ICE: 009876543210987)
  - *TransLog Maroc Logistique SA* (Tanger, ICE: 004567890123456)
  - *Carrières & Granulats du Rif SARL* (Tétouan, ICE: 007890123456789)
  - *Société Sucrière & Agroalimentaire Tadla* (Béni Mellal, ICE: 003210987654321)
  - *Ciments & Matériaux de l'Atlas SA* (Casablanca, ICE: 006543210987654)
  - *AgriMaroc Primeurs Distribution SARL* (Agadir, ICE: 008901234567890)
- **5 Fournisseurs spécialisés** :
  - *Pesage Equipements Industrie Europe SAS* (Lyon)
  - *Capteurs & Composants Maroc SARL* (Casablanca)
  - *Dini Argeo Maroc Distribution* (Casablanca)
  - *Métallurgie & Châssis du Nord SARL* (Tanger)
  - *Fournitures Industrielles & Câbles du Maroc* (Rabat)
- **Référentiel complet** : 5 Catégories, 5 Types de produits, 5 Marques, 6 Unités de mesure (`U`, `kg`, `t`, `m`, `L`, `FF`).

#### Phase 5 : Catalogue Commercial & Multi-Dépôts
- 21 articles représentatifs du pesage industriel : ponts-bascules métalliques 60T et béton 80T, plateformes de pesage 1500kg et pèse-palettes, capteurs de compression 30T OIML C3, indicateurs numériques homologués IP68, terminaux tactiles, boîtes de raccordement inox 6 voies, et forfaits de contrôle métrologique (non stockés).
- 4 Dépôts opérationnels :
  - `DEP-TNG` : *Dépôt Principal Tanger*
  - `DEP-CAS` : *Dépôt Régional Casablanca*
  - `DEP-RBT` : *Dépôt Régional Rabat*
  - `ATEL-TNG` : *Atelier SAV & Métrologie Tanger*

#### Phases 6, 7 & 8 : Cycles de Vente & Décrémentation des Stocks
- 9 Devis créés avec ventilation de remises, TVA 20%, délais de livraison et validité.
- Conversion en commandes de vente avec affectation de dépôt source.
- Bons de livraison (`BL-202610-0001` à `BL-202610-0007`) déclenchant la décrémentation immédiate et traçable des quantités stockées dans le dépôt sélectionné.

#### Phases 9, 10 & 11 : Facturation, Achats & Réceptions Fournisseurs
- Émission des factures clients avec restes dus et échéances conformes.
- Commandes d'achats (`PO-202610-0001` à `PO-202610-0007`) ne modifiant pas les stocks avant réception.
- Réceptions confirmées (`REC-202610-0001` à `REC-202610-0007`) incrémentant le stock dans le dépôt de réception assigné.
- Factures fournisseurs rattachées (`FF-202610-0001` à `FF-202610-0005`) strictement isolées du journal des ventes.

#### Phase 12 : Règlements, Avoirs & Réintégration en Stock
- Enregistrement de règlements complets et partiels (Virements bancaires BMCE/Attijari, Chèques, Espèces).
- Création de l'avoir `AV-202610-0001` avec réintégration en stock de type `CUSTOMER_RETURN` et blocage des sur-avoirs.

#### Phases 14 & 15 : Caisse, Dépenses & Flotte Automobile
- 10 dépenses réelles (Loyers, Électricité Amendis, Fibre, Fournitures) et 3 contrats récurrents.
- 9 véhicules de société suivis avec relevés kilométriques, pleins de carburant calculés automatiquement (MAD = Litres $\times$ Prix/L) et opérations de maintenance.
- **Séparation stricte** : Les pièces d'entretien automobile (filtres, huile, plaquettes) sont enregistrées manuellement dans le carnet d'entretien du véhicule et ne polluent pas le catalogue commercial des balances.

#### Phases 16 & 17 : Visionneuse 360°, Équipements de Pesage & Métrologie
- **Visionneuse 360° des véhicules** :
  - Rotation automatique fluide et constante.
  - Vitesses proportionnelles calibrées : `0.5x` (24s / tour), `1.0x` (12s / tour), `2.0x` (6s / tour).
  - Contrôle manuel intuitif par glisser-déposer.
- **10 Équipements clients** (Ponts-bascules et balances) rattachés aux sites industriels des clients.
- **8 Interventions de pesage** avec fiches d'intervention détaillées (causes, diagnostics, travaux d'étalonnage aux poids étalons, coûts de main-d'œuvre et pièces de rechange).

#### Phase 19 : Qualité des Impressions PDF & Exports Excel
- Les boutons d'aperçu document ouvrent des fenêtres formatées pour l'impression A4 grâce aux règles CSS `@media print` intégrées (logo proportionné, coordonnées légales émetteur/client avec ICE, masquage de la barre de navigation et des boutons).
- Les exports Excel sous `/api/v1/exports/` génèrent des fichiers binaires `.xlsx` valides et directement exploitables.

---

### 4. ANOMALIES IDENTIFIÉES ET CORRIGÉES LORS DU CYCLE

| Réf | Composant | Description du problème | Solution appliquée | Statut |
| :--- | :--- | :--- | :--- | :---: |
| **BUG-360-01** | `Vehicle360Viewer.tsx` | Vitesse de rotation 360° incontrôlable et excessive, y compris en sélectionnant `0.5x`. | Refonte du calcul de délai de trame avec multiplicateur de vitesse inversé (`duration / (fps * speed)`), timer unique et remise à zéro propre sur changement de vitesse. | **CORRIGÉ** |
| **BUG-AUTH-02** | `apps/frontend/src/lib/api.ts` | Erreurs 401 intermittentes et déconnexions brutales lors de requêtes concurrentes vers `/auth/me`. | Mise en place d'une file d'attente de rafraîchissement de token (`isRefreshing`, `failedQueue`) et exclusion de `/auth/me` de la boucle récursive. | **CORRIGÉ** |
| **BUG-MEDIA-03** | `apps/frontend/src/lib/api.ts` | Erreur 422 Unprocessable Entity lors de l'upload d'images ou de vidéos de véhicules via `FormData`. | Détection automatique des instances `FormData` pour supprimer le header forcé `Content-Type: application/json`, permettant au navigateur de générer le bon `multipart/form-data; boundary=...`. | **CORRIGÉ** |
| **BUG-FLEET-04** | `VehicleMaintenanceModal.tsx` | Contrainte obligeant la sélection d'articles du catalogue commercial pour les pièces de maintenance véhicule. | Implémentation de champs de saisie manuelle de désignation et référence pour les consommables d'atelier, étanches au catalogue commercial. | **CORRIGÉ** |
| **BUG-DOSSIER-05**| `VehicleDetailModal.tsx` | Impossibilité d'ouvrir les actions d'entretien (`Relever Compteur`, `Ajouter un Plein`) directement depuis le dossier ouvert. | Gestion de sous-modals empilables avec rafraîchissement réactif de l'état local du véhicule sans fermeture intempestive. | **CORRIGÉ** |

---

### 5. RÉSULTATS DES VÉRIFICATIONS AUTOMATISÉES 

1. **Pytest Backend** :
   ```text
   .venv\Scripts\python.exe -m pytest -q
   152 passed, 11 warnings in 268.05s (0:04:28)
   ```
   *Résultat : 100% de réussite sur l'ensemble de la suite de tests automatisés.*

2. **Cohérence des Migrations Alembic** :
   ```text
   .venv\Scripts\python.exe -m alembic heads
   d2e3f4a5b6c7 (head)

   .venv\Scripts\python.exe -m alembic current
   d2e3f4a5b6c7 (head)

   .venv\Scripts\python.exe -m alembic check
   No new upgrade operations detected. Schema is synchronized.
   ```
   *Résultat : La base de données PostgreSQL est strictement alignée avec le schéma SQLAlchemy.*

3. **Compilation et Validation Frontend** :
   ```text
   npm run build
   $ tsc -b && vite build
   ✓ 1716 modules transformed.
   dist/index.html                   0.85 kB │ gzip:  0.42 kB
   dist/assets/index-D2j59-b1.css   75.83 kB │ gzip: 12.39 kB
   dist/assets/index-Bh8r79fC.js  1,514.86 kB │ gzip: 409.81 kB
   ✓ built in 12.87s
   ```
   *Résultat : 0 erreur TypeScript, 0 erreur de bundling.*

---

### 6. COMPTES DE DÉMONSTRATION DISPONIBLES

| Identifiant | Rôle | Mot de passe | Usage conseillé en démonstration |
| :--- | :--- | :--- | :--- |
| `admin@example.com` | Administrateur Système | `CHANGE_THIS_PASSWORD` | Démonstration complète de l'ensemble des modules |
| `admin_gestion` | Admin Gestion | `Admin@123456` | Gestion globale, validation des stocks et achats |
| `resp_commercial` | Responsable Commercial | `Commercial@123456` | Devis, Commandes clients, Factures de vente |
| `comptable` | Comptable | `Compta@123456` | Règlements, Factures d'achat, Dépenses, Caisse |
| `technicien_sav` | Technicien SAV & Métrologie | `Tech@123456` | Flotte, Maintenances, Interventions de pesage |

---

### 7. CONCLUSION ET RECOMMANDATIONS

L'application **ERP PESAGE 2000** est dans un état optimal pour être présentée à un client professionnel :
- Les données de démonstration sont cohérentes, réalistes et interconnectées sur l'ensemble des modules.
- Les indicateurs du tableau de bord affichent des métriques réelles non nulles.
- La visionneuse 360° et le module flotte fonctionnent sans saccade ni vitesse anormale.
- La séparation entre métrologie industrielle et maintenance du parc automobile est parfaitement respectée.
- Le guide pas à pas [CLIENT-DEMO-VIDEO-GUIDE.md](file:///c:/Users/USER/Desktop/ERP-Platform/docs/qa/CLIENT-DEMO-VIDEO-GUIDE.md) permet de dérouler la présentation en toute sérénité.
