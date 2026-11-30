# GUIDE D'ENREGISTREMENT VIDÉO POUR DÉMONSTRATION CLIENT
## ERP PESAGE 2000 — PARCOURS MÉTIER INTÉGRAL & SCÉNARIOS RÉELS

Ce guide détaille pas à pas la séquence idéale pour enregistrer une vidéo de démonstration professionnelle ou réaliser une présentation en direct d'**ERP Pesage 2000**.
Tous les enregistrements, codes, matricules et chiffres mentionnés dans ce guide **existent réellement** dans la base locale de développement.

---

### PRÉ-REQUIS & CONFIGURATION DU POSTE        

1. **Serveurs actifs** :
   - Frontend : [http://localhost:5173](http://localhost:5173/)
   - Backend API : [http://localhost:8000](http://localhost:8000/) (API Docs: `/docs`)
2. **Navigateur recommandé** : Google Chrome ou Chromium en plein écran (1920x1080), zoom 100%.
3. **Compte de connexion** :
   - Identifiant : `admin@example.com` (ou `admin_gestion`)
   - Mot de passe : Compte administrateur local de développement

---

### SÉQUENCE DE DÉMONSTRATION CHRONOLOGIQUE

```mermaid
flowchart LR
    A[1. Dashboard & KPIs] --> B[2. Référentiels & Catalogue]
    B --> C[3. Cycle Ventes & Stocks]
    C --> D[4. Cycle Achats & Réceptions]
    D --> E[5. Règlements & Avoirs]
    E --> F[6. Dépenses & Caisse]
    F --> G[7. Flotte, 360° & Maintenance]
    G --> H[8. Équipements Clients & Métrologie]
    H --> I[9. Documents & Exports]
```

---

### ÉTAPE 1 : TABLEAU DE BORD & INDICATEURS CLÉS (DASHBOARD)

- **Menu / Page** : `Tableau de bord` (`/` ou `/dashboard`)
- **Action à réaliser** :
  1. Afficher la vue globale d'accueil.
  2. Pointer les cartes KPI du haut :
     - **Chiffre d'Affaires** (historique multi-exercices 2025/2026).
     - **Commandes en cours** et **Factures en attente**.
     - **Valeur du Stock** consolidée sur l'ensemble des dépôts.
     - **Taux de recouvrement** et alertes d'impayés.
  3. Utiliser le sélecteur de période temporelle :
     - Filtrer sur l'exercice **2026** puis sur l'exercice **2025**.
     - Constater la mise à jour immédiate et fluide des graphiques sans rechargement lourd.
- **Règle métier démontrée** : Consolidation financière et analytique en temps réel alimentée par les transactions réelles de la base (zéro valeur factice).

---

### ÉTAPE 2 : FICHIER CLIENTS & DOSSIER PARTENAIRE 360°

- **Menu / Page** : `Partenaires` $\to$ `Clients` (`/customers`)
- **Enregistrement à sélectionner** : **Atlas BTP Maroc SA** (`CLI-2026-0001`, Casablanca)
- **Action à réaliser** :
  1. Montrer la liste des 7 clients marocains avec recherche instantanée par nom ou ville.
  2. Cliquer sur le client **Atlas BTP Maroc SA** pour ouvrir sa fiche détaillée.
  3. Parcourir les onglets du dossier client :
     - **Vue d'ensemble** : coordonnées, ICE (`001234567890123`), encours financier.
     - **Devis** : présence du devis validé `DEV-202610-0001` (316 680,00 MAD).
     - **Ventes** : commande rattachée `VTE-202610-0001`.
     - **Bons de Livraison** : bon `BL-202610-0001` livré.
     - **Factures Vente** : facture `FAC-202610-0001` payée intégralement.
     - **Équipements** : pont-bascule métallique 60T installé sur chantier Tit Mellil.
     - **Interventions** : intervention métrologique `INT-2026-0001` effectuée.
- **Règle métier démontrée** : Vue client 360° unifiée ; chaque transaction est immédiatement rattachée à la fiche partenaire sans rupture d'information.

---

### ÉTAPE 3 : FOURNISSEURS & CATALOGUE DE PESAGE INDUSTRIEL

- **Menu / Page** : `Catalogue` $\to$ `Produits` (`/products`)
- **Action à réaliser** :
  1. Présenter la structure du catalogue : 21 références spécialisées en pesage.
  2. Filtrer par catégorie :
     - *Ponts-Bascules* (ex : Pont Métallique 60T 18x3m `PB-MET-60T`).
     - *Balances Industrielles* (ex : Plateforme 1500kg `BAL-IND-1500`).
     - *Capteurs de Pesage* (ex : Capteur Compression 30T `CPT-COMP-30T`).
     - *Indicateurs & Terminaux* (ex : Indicateur Homologué IP68 `IND-DINI-DFW`).
     - *Prestations de Service* : Forfait Étalonnage Poids Lourds `SRV-CALIB-01` (Article non stocké).
  3. Ouvrir la fiche d'un article stocké (ex : `CPT-COMP-30T`) et montrer le paramétrage TVA (20%), prix d'achat, prix de vente et suivi du stock par dépôt.
- **Règle métier démontrée** : Coexistence transparente d'articles physiques avec gestion fine de stock et de prestations de métrologie non stockées.

---

### ÉTAPE 4 : CYCLE DE VENTE COMPLET (DEVIS $\to$ COMMANDE $\to$ LIVRAISON $\to$ FACTURE)

- **Menu / Page** : `Ventes` $\to$ `Devis` (`/quotes`)
- **Enregistrement à sélectionner** : **DEV-202610-0001** (Client : *Atlas BTP Maroc SA*)
- **Action à réaliser** :
  1. Ouvrir le devis `DEV-202610-0001` :
     - Montrer le détail des lignes (Pont bascule 60T, Indicateur IP68, 6 Capteurs 30T, Forfait montage).
     - Vérifier les totaux : Sous-total HT 263 900,00 MAD, Remise commerciale, TVA 20%, Total TTC 316 680,00 MAD.
     - Souligner les mentions professionnelles : délai de livraison (3 semaines) et validité (30 jours).
  2. Passer au menu `Commandes de Vente` (`/sales`) :
     - Montrer la commande issue du devis : **VTE-202610-0001**.
     - Souligner que le stock physique est alloué au **Dépôt Principal Tanger** (`DEP-TNG`).
  3. Passer au menu `Bons de Livraison` (`/delivery-notes`) :
     - Ouvrir **BL-202610-0001** rattaché à cette vente.
     - Statut : `LIVRÉ` (`DELIVERED`).
  4. Aller dans `Stocks` $\to$ `Mouvements` (`/stock/movements`) :
     - Montrer la ligne de sortie automatique de stock horodatée avec référence `VTE-202610-0001` / `BL-202610-0001`.
- **Règle métier démontrée** : Traçabilité totale de l'offre commerciale jusqu'à la décrémentation automatique du dépôt source approprié.

---

### ÉTAPE 5 : FACTURATION CLIENT & ENCAISSEMENTS PARTIELS

- **Menu / Page** : `Ventes` $\to$ `Factures Vente` (`/invoices`)
- **Cas 1 : Facture Soldée**
  - Sélectionner **FAC-202610-0001** (Atlas BTP, 316 680,00 MAD).
  - Statut : `PAYÉE` (`PAID`), Reste à payer : `0,00 MAD`.
  - Montrer l'historique de règlement par Virement bancaire.
- **Cas 2 : Facture avec Paiement Partiel & Retard**
  - Sélectionner **FAC-202610-0002** (Société Industrielle du Nord, Montant : 128 640,00 MAD).
  - Reste à payer : `53 160,00 MAD`.
  - Statut : `EN RETARD` (`OVERDUE`) avec badge visuel clair.
  - Cliquer sur le bouton **Payer** / **Ajouter un règlement** :
    - Montrer la validation du solde restant qui empêche tout sur-encaissement.
- **Règle métier démontrée** : Gestion rigoureuse des états d'échéance, calcul précis des reliquats et prévention des doublons de paiement.

---

### ÉTAPE 6 : GESTION DES RETOURS & AVOIRS CLIENTS (CREDIT NOTES)

- **Menu / Page** : `Ventes` $\to$ `Avoirs Clients` (`/credit-notes`)
- **Enregistrement à sélectionner** : **AV-202610-0001**
- **Action à réaliser** :
  1. Ouvrir l'avoir `AV-202610-0001` émis sur la facture `FAC-202610-0002`.
  2. Motif : *Retour marchandise pour remplacement sous garantie* (1 Capteur de pesage).
  3. Montrer que l'option **Retour en stock** est activée (`return_to_stock = True`).
  4. Basculer sur `Stocks` $\to$ `Mouvements` :
     - Vérifier la ligne de réintégration en stock de type `CUSTOMER_RETURN`.
  5. Expliquer la sécurité métier : le montant de l'avoir est plafonné au montant de la facture d'origine (aucun sur-avoir autorisé).
- **Règle métier démontrée** : Réintégration automatique et sécurisée des retours matériels en stock sans distorsion comptable.

---

### ÉTAPE 7 : FLUX D'ACHATS & RÉCEPTIONS FOURNISSEURS

- **Menu / Page** : `Achats` $\to$ `Commandes Fournisseurs` (`/purchases`)
- **Enregistrement à sélectionner** : **PO-202610-0001** (Fournisseur : *Pesage Equipements Industrie Europe SAS*)
- **Action à réaliser** :
  1. Montrer la commande d'achat validée (1 310 760,00 MAD).
  2. Aller dans `Achats` $\to$ `Bons de Réception` (`/purchase-receipts`) :
     - Ouvrir la réception **REC-202610-0001**.
     - Dépôt de destination : **Dépôt Principal Tanger** (`DEP-TNG`).
     - Statut : `CONFIRMÉ` (`CONFIRMED`).
  3. Montrer la facture d'achat associée : **FF-202610-0001** dans le registre strict `Factures Achat`.
  4. Souligner que les factures d'achat n'apparaissent **jamais** dans les factures de vente (isolation stricte).
- **Règle métier démontrée** : Augmentation du stock physique uniquement à la confirmation de réception en magasin, indépendamment de la simple saisie du bon de commande.

---

### ÉTAPE 8 : DÉPENSES COURANTES & CHARGES RÉCURRENTES (CAISSE)

- **Menu / Page** : `Dépenses` (`/expenses`)
- **Action à réaliser** :
  1. Afficher le journal des 10 dépenses enregistrées (Loyers, Amendis, Lydec, Assurances, Fournitures atelier).
  2. Filtrer par catégorie (ex : *Loyers et charges locatives*).
  3. Montrer le total consolidé et la ventilation par mode de paiement (Virement / Chèque / Espèces).
  4. Ouvrir l'onglet `Charges Récurrentes` :
     - Présenter les 3 contrats réguliers (Loyer Tanger, Loyer Casa, Internet Fibre).
     - Montrer le bouton **Générer les dépenses du mois** et expliquer le mécanisme d'idempotence (aucun doublon créé si le mois a déjà été généré).
- **Règle métier démontrée** : Maîtrise des charges fixes et variables avec automatisation sécurisée des écritures récurrentes.

---

### ÉTAPE 9 : FLOTTE AUTOMOBILE, VISIONNEUSE 360° & MAINTENANCE ATELIER

- **Menu / Page** : `Véhicules & Flotte` (`/vehicles`)
- **Enregistrement à sélectionner** : **Renault Master Fourgon L3H2** (Matricule : `45892-A-40`)
- **Action à réaliser** :
  1. Ouvrir le dossier du véhicule `45892-A-40` :
     - Montrer les caractéristiques : Diesel, Chauffeur attitré (Tariq El Amrani), Kilométrage actuel (`48 500 km`).
  2. **Démonstration de la visionneuse 360°** :
     - Cliquer sur l'onglet `Photos & 360°`.
     - Lancer la rotation automatique : la vitesse est désormais parfaitement fluide et réaliste.
     - Tester les sélecteurs de vitesse :
       - `0.5x` (rotation lente et détaillée en 24 secondes).
       - `1.0x` (vitesse standard équilibrée en 12 secondes).
       - `2.0x` (vue rapide dynamique en 6 secondes).
     - Tester l'interaction manuelle : glisser avec la souris pour faire pivoter le véhicule angle par angle.
  3. **Actions instantanées dans le dossier** :
     - Montrer les boutons d'action : `Relever Compteur`, `Ajouter un Plein`, `Nouvelle Opération`.
     - Cliquer sur `Ajouter un Plein` : le modal s'ouvre instantanément sans quitter le dossier.
     - Montrer le calcul automatique du carburant (Litres $\times$ Prix/L = Total MAD).
  4. **Onglet Maintenance & Pièces Manuelles** :
     - Ouvrir une opération d'entretien (ex : *Vidange moteur 15 000 km & Filtres*).
     - Montrer les consommables saisis manuellement (Huile 5W30 synthèse, Joint de vidange) avec leur coût propre.
     - **Souligner le point clé** : Ces pièces d'atelier n'encombrent pas le catalogue commercial de vente de balances.
- **Règle métier démontrée** : Gestion complète du cycle de vie de la flotte interne, étanchéité absolue entre consommables de maintenance et catalogue commercial, et visualisation 360° fluide.

---

### ÉTAPE 10 : ÉQUIPEMENTS DE PESAGE CLIENTS & INTERVENTIONS MÉTROLOGIE

- **Menu / Page** : `Maintenance Pesage` $\to` `Équipements Clients` (`/equipments`)
- **Action à réaliser** :
  1. Présenter le parc de 10 instruments de pesage installés chez les clients.
  2. Sélectionner **EQ-2026-0001** :
     - Désignation : *Pont-Bascule Métallique 60T (18m x 3m)*.
     - Client : *Atlas BTP Maroc SA*.
     - Site : *Chantier Autoroute Tit Mellil*.
     - Caractéristiques : Portée max 60 000 kg, échelon 20 kg.
  3. Basculer sur `Interventions Techniques` (`/interventions`) :
     - Ouvrir **INT-2026-0001** rattachée à cet équipement.
     - Technicien affecté : *Omar Idrissi* (Chef d'atelier & Métrologue).
     - Statut : `TERMINÉE` (`COMPLETED`).
     - Diagnostic : Dérive du zéro sur capteur n°4 suite aux intempéries.
     - Travaux réalisés : Remplacement boîte de raccordement inox, réétalonnage aux masses étalons de 20T.
     - Coûts détaillés : Main d'œuvre, Déplacement, Pièces de rechange.
- **Règle métier démontrée** : Séparation rigoureuse entre la maintenance du parc automobile interne et les interventions de métrologie légale chez les clients industriels.

---

### ÉTAPE 11 : QUALITÉ DES DOCUMENTS (PDF A4) & EXPORTS EXCEL

- **Menu / Page** : `Ventes` $\to` `Devis` ou `Factures`
- **Action à réaliser** :
  1. Ouvrir le devis `DEV-202610-0001` et cliquer sur **Aperçu Document / Imprimer**.
  2. Montrer la mise en page A4 professionnelle :
     - En-tête officiel avec logo Pesage 2000 aux proportions parfaites.
     - Coordonnées de l'émetteur et du client avec ICE / Identifiant Fiscal.
     - Tableau des lignes avec prix unitaires, remises et ventilation de TVA.
     - Mentions de validité et signature.
     - **Absence totale de barre latérale ERP, bouton ou chrome navigateur** grâce aux feuilles de style `@media print`.
  3. Démonstration de l'export Excel :
     - Aller dans `Produits`, `Ventes` ou `Clients` et cliquer sur **Exporter Excel**.
     - Montrer le téléchargement direct du fichier `.xlsx` structuré et immédiatement exploitable par la direction financière.
- **Règle métier démontrée** : Documents prêts pour signature client conformes aux normes administratives et fiscales marocaines.

---

### RÉSUMÉ DES ENREGISTREMENTS PHARES À UTILISER

| Module | Code / Réf exacte | Partenaire / Objet | Point fort à commenter |
| :--- | :--- | :--- | :--- |
| **Client** | `CLI-2026-0001` | Atlas BTP Maroc SA | Dossier 360°, historique complet devis/factures |
| **Devis** | `DEV-202610-0001` | Atlas BTP Maroc SA | 316 680 MAD TTC, 4 lignes d'articles, remise |
| **Commande Vente** | `VTE-202610-0001` | Atlas BTP Maroc SA | Décrémentation automatique du Dépôt Tanger |
| **Bon de Livraison** | `BL-202610-0001` | Atlas BTP Maroc SA | Statut Livré, traçabilité sortie d'entrepôt |
| **Facture Vente** | `FAC-202610-0001` | Atlas BTP Maroc SA | Soldée (316 680 MAD payés par Virement) |
| **Facture En Retard**| `FAC-202610-0002` | Société Industrielle du Nord | 53 160 MAD restant dus, badge rouge alerte |
| **Avoir Client** | `AV-202610-0001` | Société Industrielle du Nord | 15 480 MAD avec retour physique en stock |
| **Achat Fournisseur**| `PO-202610-0001` | Pesage Equipements Europe | 1 310 760 MAD, réceptionné dans Dépôt Tanger |
| **Véhicule Flotte** | `45892-A-40` | Renault Master Fourgon L3H2 | Visionneuse 360° fluide (0.5x, 1x, 2x), carnet d'entretien |
| **Équipement Client** | `EQ-2026-0001` | Pont-Bascule Métallique 60T | Installé sur chantier Tit Mellil |
| **Intervention** | `INT-2026-0001` | Étalonnage Pont-Bascule | Rapport d'étalonnage avec pièces et main d'œuvre |

---

*Fin du guide. L'application est prête, stable et entièrement configurée pour l'enregistrement client.*
