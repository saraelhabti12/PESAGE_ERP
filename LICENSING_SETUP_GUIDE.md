# LICENSING_SETUP_GUIDE — ERP PESAGE + Licensing Platform R2 (Windows 11, PowerShell)

Les deux projets restent **séparés** : deux dossiers, deux backends, deux bases de données.
Aucune commande de ce guide ne supprime une base, un volume ou un conteneur.

## 0. Ports et rôles

| Service | Dossier | Port | Base de données |
|---|---|---|---|
| Licensing Authority R2 (API) | `PESAGE-Licensing-Platform-R2-WITH-FRONTEND\backend` | **8100** | sa propre base (SQLite de dev ou PostgreSQL 5433) |
| Console propriétaire R2 (création des licences) | `...R2-WITH-FRONTEND\frontend` | **5175** | — |
| Backend ERP | `ERP-Platform\apps\backend` | **8001** (local) | PostgreSQL ERP **5432** (Docker `erp_postgres`) |
| Frontend ERP | `ERP-Platform\apps\frontend` | **5173** | — |

> **Important — HTTPS.** Le SDK refuse `http://` vers un autre hôte que `localhost`/`127.0.0.1`.
> En développement, lancez donc le **backend ERP sur Windows** (pas dans Docker) pour joindre R2 sur
> `http://127.0.0.1:8100`. En production, `LICENSING_API_URL` doit être une adresse **https://**.

Dans ce guide, remplacez `C:\PESAGE` par votre dossier :
```powershell
$R2  = "C:\PESAGE\PESAGE-Licensing-Platform-R2-WITH-FRONTEND"
$ERP = "C:\PESAGE\PESAGE-ERP-WITH-LICENSING-R2\ERP-Platform"
```

---

## 1. Démarrer la Licensing Authority R2 (premier lancement)

```powershell
cd "$R2\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env          # si .env n'existe pas encore
```
Dans `$R2\backend\.env`, pour un poste de **développement** :
```ini
ENVIRONMENT=development
LICENSING_DATABASE_URL=sqlite:///./licensing_dev.db
ED25519_KEYS_DIR=../.keys
ACTIVE_SIGNING_KID=pesage-dev-2026-v2
LICENSE_KEY_HMAC_SECRET=<coller la valeur 1 ci-dessous>
ADMIN_JWT_SECRET=<coller la valeur 2 ci-dessous>
CORS_ORIGINS=http://localhost:5175
```
```powershell
# deux secrets différents (valeur 1 puis valeur 2)
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"

# paire de clés de DÉVELOPPEMENT (la clé privée reste dans $R2\.keys, jamais dans l'ERP)
.\.venv\Scripts\python.exe scripts\generate_keypair.py --kid pesage-dev-2026-v2 --output-dir ..\.keys

.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\bootstrap_owner.py --email proprietaire@pesage2000.ma --full-name "Propriétaire PESAGE"
```
Lancement (Terminal 1) :
```powershell
cd "$R2\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8100
```
Vérification : `Invoke-RestMethod http://127.0.0.1:8100/health`

Console propriétaire (Terminal 2, facultatif) :
```powershell
cd "$R2\frontend"; npm install; Copy-Item .env.example .env; npm run dev     # http://localhost:5175
```

## 2. Créer le client et la licence (côté éditeur)

Dans la console http://localhost:5175 : **Clients → Nouveau** (ex. code `PES-CAS-01`), puis
**Licences → Nouvelle** (type COMMERCIAL, 1 installation). Notez la **clé de licence** (affichée une seule fois)
et le **code société**.

Alternative PowerShell :
```powershell
$api = "http://127.0.0.1:8100"
$tok = (Invoke-RestMethod "$api/v1/admin/auth/login" -Method Post -ContentType "application/json" `
        -Body (@{ email = "proprietaire@pesage2000.ma"; password = (Read-Host "Mot de passe") } | ConvertTo-Json)).access_token
$h = @{ Authorization = "Bearer $tok" }
$c = Invoke-RestMethod "$api/v1/admin/customers" -Method Post -Headers $h -ContentType "application/json" `
        -Body (@{ company_code = "PES-CAS-01"; legal_name = "Pesage Casablanca Distribution SARL" } | ConvertTo-Json)
$l = Invoke-RestMethod "$api/v1/admin/licenses" -Method Post -Headers $h -ContentType "application/json" `
        -Body (@{ customer_id = $c.id; license_type = "COMMERCIAL"; expires_at = "2027-12-31T23:59:59Z"; max_installations = 1 } | ConvertTo-Json)
$l.license_key      # à remettre au client par un canal sûr
```

## 3. Configurer l'ERP

1. **Clé publique** (jamais la privée) :
   ```powershell
   Copy-Item "$R2\.keys\pesage-dev-2026-v2_public.pem" "$ERP\apps\backend\app\licensing\trusted_keys\"
   ```
2. **Variables** — `apps\backend\.env` n'est pas dans l'archive (il contient des identifiants).
   Reprenez votre ancien fichier ou copiez le modèle, puis ajoutez/ajustez :
   ```powershell
   cd "$ERP\apps\backend"
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   notepad .env
   ```
   ```ini
   LICENSING_ENABLED=true
   LICENSING_API_URL=http://127.0.0.1:8100
   LICENSING_COMPANY_CODE=PES-CAS-01         # EXACTEMENT le code société de la licence
   LICENSING_TRUSTED_KEYS_DIR=app/licensing/trusted_keys
   LICENSING_INSTALLATION_ID_FILE=data/installation.id
   LICENSING_SUPPORT_CONTACT=support@pesage2000.ma
   ```
   Configurez le code société **avant** d'activer : la licence d'une autre société est refusée, mais
   l'éditeur a déjà réservé le siège pour ce serveur.

3. **Fichiers téléversés** — `apps\backend\uploads\` (photos de véhicules, pièces jointes PDF) n'est pas dans
   l'archive, car il peut contenir des documents clients. Recopiez votre dossier existant :
   ```powershell
   Copy-Item -Recurse "C:\ancien\ERP-Platform\apps\backend\uploads\*" "$ERP\apps\backend\uploads\"
   ```

## 4. Base ERP : appliquer uniquement la migration de licence

```powershell
cd $ERP
docker compose up -d postgres redis          # démarre seulement la base (rien n'est supprimé)
# sauvegarde préalable (recommandé)
docker exec erp_postgres pg_dump -U erp_user erp_db > "$ERP\backup_avant_licence.sql"

cd "$ERP\apps\backend"
python -m venv .venv                          # le .venv n'est pas dans l'archive
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic current        # doit afficher f4a5b6c7d8e9
.\.venv\Scripts\python.exe -m alembic upgrade a7b8c9d0e1f2
.\.venv\Scripts\python.exe -m alembic current        # a7b8c9d0e1f2 (head)
```
La migration crée uniquement la table `erp_licensing_state` et un trigger NOTIFY ; aucune table existante
n'est modifiée. N'appliquez **jamais** cette commande sur la base réelle du client sans sauvegarde.

## 5. Lancer l'ERP

Si les conteneurs `erp_backend` / `erp_frontend` tournent, arrêtez-les (ils occupent 5173 et ne peuvent pas
joindre R2 en http) :
```powershell
cd $ERP; docker compose stop backend frontend
```
Terminal 3 — backend ERP :
```powershell
cd "$ERP\apps\backend"
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```
Au démarrage, le journal affiche `Installation identity <uuid> (GENERATED)` puis `(VERIFIED)` aux démarrages suivants.

Terminal 4 — frontend ERP :
```powershell
cd "$ERP\apps\frontend"
pnpm install
pnpm dev
```

## 6. Tester l'activation

1. Ouvrir **http://localhost:5173**, se connecter en administrateur → redirection vers **/activation**.
2. Coller la clé de licence → **Activer la licence** → écran de succès (client, type, expiration, sièges).
3. **Accéder au tableau de bord** ; menu **Administration → Licence** pour le détail et « Vérifier maintenant ».

Contrôle API :
```powershell
Invoke-RestMethod http://localhost:8001/api/v1/license/status
```
Scénarios à essayer : suspendre la licence dans la console R2 puis « Vérifier maintenant » → bandeau
« lecture seule » ; la réactiver → retour à la normale ; arrêter R2 puis « Vérifier maintenant » → bandeau
« hors ligne », l'ERP reste opérationnel jusqu'à la fin du bail (7 jours).

### Tests automatisés
```powershell
cd "$ERP\apps\backend"
$env:TEST_DATABASE_URL = "postgresql://erp_user:erp_password@localhost:5432/erp_test_db"   # base de TEST uniquement
.\.venv\Scripts\python.exe -m pytest tests -q                                  # suite complète (licence hors suite: désactivée)
.\.venv\Scripts\python.exe -m pytest tests\test_licensing_unit.py -q           # licence, sans serveur R2

# bout en bout contre une autorité R2 JETABLE (jamais la production)
$env:R2_TEST_URL = "http://127.0.0.1:8100"
$env:R2_TEST_OWNER_EMAIL = "proprietaire@pesage2000.ma"
$env:R2_TEST_OWNER_PASSWORD_FILE = "C:\PESAGE\r2_owner_password.txt"
New-Item -ItemType Directory -Force C:\PESAGE\r2_public_keys | Out-Null
Copy-Item "$R2\.keys\pesage-dev-2026-v2_public.pem" C:\PESAGE\r2_public_keys\
$env:R2_TEST_PUBLIC_KEYS_DIR = "C:\PESAGE\r2_public_keys"   # dossier ne contenant QUE la clé publique
.\.venv\Scripts\python.exe -m pytest tests\test_licensing_r2_integration.py -q
```
Ces tests créent des clients/licences de test dans R2 : utilisez une base R2 de développement.
Le SDK refuse tout dossier de clés contenant une clé privée, d'où le dossier dédié.

## 7. Arrêter proprement

- Terminaux uvicorn / pnpm / npm : **Ctrl+C**.
- Conteneurs ERP : `cd $ERP; docker compose stop` — **ne jamais** utiliser `docker compose down -v`.
- Aucune donnée de licence n'est perdue à l'arrêt : l'état est dans `erp_licensing_state` et
  `apps\backend\data\installation.id`.

## 8. Production (rappels)

- `APP_ENV=production` : la licence ne peut pas être désactivée (`LICENSING_ENABLED=false` est ignoré).
- `LICENSING_API_URL=https://licences.votre-domaine.ma` (TLS valide ; aucune redirection suivie).
- Clé publique **de production** dans `trusted_keys` (pendant une rotation : les deux clés).
- `apps/backend/data/` sur un stockage persistant ; ne jamais copier `installation.id` vers un autre serveur
  (déménagement de serveur = transfert de licence chez l'éditeur).
- Docker : le dossier `apps/backend` est monté dans le conteneur, donc `data/installation.id` persiste sur l'hôte.

## 9. Dépannage (codes affichés sur la page d'activation / Licence)

| Code | Cause | Action |
|---|---|---|
| `COMPANY_IDENTITY_NOT_CONFIGURED` | `LICENSING_COMPANY_CODE` vide | renseigner le code société, redémarrer le backend |
| `NO_TRUSTED_KEYS` / `TRUSTED_KEYS_INVALID` | pas de `*_public.pem`, ou une clé privée déposée | copier la clé **publique** seulement |
| `LICENSING_API_URL_INVALID` | `http://` vers un hôte distant | utiliser `https://` (ou 127.0.0.1 en dev) |
| `STORAGE_UNAVAILABLE` | migration non appliquée | `alembic upgrade a7b8c9d0e1f2` |
| `INSTALLATION_IDENTITY_CONFLICT` / `_CORRUPT` | base et fichier `installation.id` différents (clone, restauration) | `python -m app.licensing.cli show-identity`, puis décision administrateur `resolve-identity --use db|disk --yes` |
| `COMPANY_IDENTITY_MISMATCH` | licence émise pour une autre société | vérifier le code société |
| `MAX_INSTALLATIONS_EXCEEDED` | licence déjà active sur un autre serveur | transfert à demander à l'éditeur |
| `INVALID_SIGNATURE` / `UNTRUSTED_SIGNING_KEY` | clé publique ne correspondant pas à l'autorité | installer la bonne clé publique |
| `AUTHORITY_UNREACHABLE` | R2 injoignable | l'ERP reste opérationnel jusqu'à la fin du bail |
| `LEASE_EXPIRED` | plus de 7 jours sans validation | rétablir la connexion puis « Vérifier maintenant » |
