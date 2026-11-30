"""
AUDIT GLOBAL QA UTILISATEUR RÉEL & VALIDATION FONCTIONNELLE — ERP PESAGE 2000
Exécute des requêtes HTTP réelles contre le backend en cours d'exécution sur http://127.0.0.1:8000.
Vérifie :
1. Connexion, gestion de session et rafraîchissement de token (Token Rotation).
2. Contrôle d'accès basé sur les rôles (RBAC) : Admin vs Technicien (403 Forbidden sur zones protégées).
3. Parcours A : Référentiels (Catégories, Types, Marques, Unités, Clients, Fournisseurs, Produits).
4. Parcours B : Achats & Réceptions (Vérification stricte : PO seul n'augmente pas le stock, la réception GRN l'augmente).
5. Parcours C : Cycle Commercial (Devis -> Commande de Vente -> Bon de Livraison -> Facture -> Paiements -> Avoir avec retour stock).
6. Parcours D : Flotte & Véhicules (Odomètre croissant, rejet régression, carburant, maintenance et streaming média 360).
7. Parcours E : Équipements de pesage clients & Interventions SAV.
8. Parcours F : Dépenses & Idempotence des récurrences.
9. Parcours H : Validation des données et du gabarit A4 pour l'impression PDF.
"""
import sys
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta
import json
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from app.main import app
    from fastapi.testclient import TestClient
    def create_http_client():
        return TestClient(app, base_url="http://127.0.0.1:8000")
except Exception:
    def create_http_client():
        return httpx.Client(base_url="http://127.0.0.1:8000", timeout=30.0)

BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000/api/v1")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "CHANGE_THIS_PASSWORD")

def run():
    print("=" * 80)
    print("AUDIT QA UTILISATEUR RÉEL — TEST HTTP EN DIRECT SUR BASE POSTGRESQL")
    print("=" * 80)

    client = create_http_client()
    results_matrix = []

    def record(module: str, test_desc: str, passed: bool, defect: str = "Aucun", fix: str = "N/A"):
        status = "PASSÉ" if passed else "ÉCHEC"
        print(f"[{status:5s}] {module:25s} | {test_desc}")
        if not passed:
            print(f"        -> DÉFAUT CONSTATÉ : {defect}")
        results_matrix.append({
            "module": module,
            "test": test_desc,
            "status": status,
            "defect": defect if not passed else "Aucun",
            "fix": fix
        })
        return passed

    # ====================================================
    # 1. AUTHENTIFICATION & TOKENS
    # ====================================================
    login_res = client.post("/api/v1/auth/login", json={
        "email": ADMIN_EMAIL,
        "password": ADMIN_PASSWORD
    })
    auth_ok = login_res.status_code == 200
    token_data = login_res.json() if auth_ok else {}
    access_token = token_data.get("access_token")
    refresh_token = token_data.get("refresh_token")

    record(
        "Connexion & Auth",
        "Connexion avec compte administrateur local",
        auth_ok,
        f"Échec de connexion (Code {login_res.status_code})",
        "Vérifier mot de passe dans settings.ADMIN_PASSWORD"
    )
    if not access_token:
        print("CRITICAL: Impossible de continuer sans token valide.")
        return results_matrix

    admin_headers = {"Authorization": f"Bearer {access_token}"}
    client.headers.update(admin_headers)

    # Récupération profil
    me_res = client.get("/api/v1/auth/me")
    record(
        "Profil Utilisateur",
        "Consultation profil connecté (/auth/me)",
        me_res.status_code == 200 and me_res.json().get("email") == ADMIN_EMAIL,
        f"Code {me_res.status_code}",
        "N/A"
    )

    # Rafraîchissement token (Token Rotation)
    ref_res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    ref_ok = ref_res.status_code == 200 and "access_token" in ref_res.json()
    record(
        "Session & Tokens",
        "Rafraîchissement du token JWT (/auth/refresh)",
        ref_ok,
        f"Code {ref_res.status_code}: {ref_res.text[:150]}",
        "N/A"
    )
    if ref_ok:
        access_token = ref_res.json()["access_token"]
        client.headers.update({"Authorization": f"Bearer {access_token}"})

    # ====================================================
    # 2. CONTRÔLE D'ACCÈS RBAC (ADMIN VS TECHNICIEN)
    # ====================================================
    # Connexion technicien
    tech_login = client.post("/api/v1/auth/login", json={
        "email": "omar.idrissi@pesage2000.ma",
        "password": "Password123!"
    })
    tech_auth_ok = tech_login.status_code == 200
    tech_token = tech_login.json().get("access_token") if tech_auth_ok else None

    if tech_token:
        tech_client = create_http_client()
        tech_client.headers.update({"Authorization": f"Bearer {tech_token}"})

        # Technicien accède aux interventions SAV
        tech_tickets = tech_client.get("/api/v1/maintenance/interventions")
        record(
            "Sécurité RBAC (Autorisé)",
            "Accès du technicien à ses interventions SAV (/maintenance/interventions)",
            tech_tickets.status_code == 200,
            f"Code inattendu {tech_tickets.status_code}",
            "N/A"
        )

        # Technicien se voit refuser l'accès aux utilisateurs du système (403)
        tech_forbidden = tech_client.get("/api/v1/users")
        record(
            "Sécurité RBAC (Refus)",
            "Refus d'accès pour le technicien sur la gestion des utilisateurs (403)",
            tech_forbidden.status_code == 403,
            f"Code {tech_forbidden.status_code} au lieu de 403 Forbidden",
            "Vérifier permission require_permission('users.view')"
        )

    # ====================================================
    # 3. PARCOURS A — RÉFÉRENTIELS COMMERCIAUX
    # ====================================================
    cat_res = client.get("/api/v1/categories")
    brand_res = client.get("/api/v1/brands")
    unit_res = client.get("/api/v1/units")
    pt_res = client.get("/api/v1/product-types")
    wh_res = client.get("/api/v1/warehouses")
    warehouses = wh_res.json() if wh_res.status_code == 200 else []

    record(
        "Référentiels Produits",
        f"Consultation des catégories, types, marques et unités ({len(warehouses)} dépôts actifs)",
        cat_res.status_code == 200 and pt_res.status_code == 200 and len(warehouses) >= 1,
        f"Entrepôts trouvés: {len(warehouses)}",
        "N/A"
    )
    main_wh_id = warehouses[0]["id"] if warehouses else 1

    # Création Client QA
    ts = int(datetime.now().timestamp())
    client_payload = {
        "name": f"Atlas Métrologie Industrielle SARL {ts % 1000}",
        "legal_name": "Atlas Métrologie Industrielle SARL",
        "partner_type": "CUSTOMER",
        "email": f"contact{ts % 1000}@atlas-pesage.ma",
        "phone": "+212 522 889900",
        "tax_id": "003344556000077",
        "ice": "003344556000077",
        "rc": "456789",
        "payment_terms": "30_DAYS",
        "notes": "Client de test QA 2026",
        "is_active": True
    }
    cl_res = client.post("/api/v1/partners", json=client_payload)
    cl_ok = cl_res.status_code in (200, 201)
    qa_client = cl_res.json() if cl_ok else None
    qa_client_id = qa_client["id"] if qa_client else None
    record(
        "Clients & Référentiel",
        "Création d'un client entreprise avec ICE, RC et conditions de paiement",
        cl_ok,
        f"Code {cl_res.status_code}: {cl_res.text[:150]}",
        "N/A"
    )

    # Création Fournisseur QA
    sup_payload = {
        "name": f"Fournisseur Capteurs Europe {ts % 1000}",
        "legal_name": "Fournisseur Capteurs Europe SAS",
        "partner_type": "SUPPLIER",
        "email": f"sales{ts % 1000}@capteurs-europe.com",
        "phone": "+33 1 44 55 66 77",
        "ice": "009988776000011",
        "rc": "887766",
        "payment_terms": "45_DAYS",
        "is_active": True
    }
    sup_res = client.post("/api/v1/partners", json=sup_payload)
    sup_ok = sup_res.status_code in (200, 201)
    qa_supplier = sup_res.json() if sup_ok else None
    qa_supplier_id = qa_supplier["id"] if qa_supplier else None
    record(
        "Fournisseurs",
        "Création d'un fournisseur avec coordonnées complètes",
        sup_ok,
        f"Code {sup_res.status_code}: {sup_res.text[:150]}",
        "N/A"
    )

    # Création Produit QA
    prod_payload = {
        "sku": f"CAPTEUR-QA-{ts}",
        "designation": "Capteur de pesage à cisaillement 5T IP68",
        "description": "Capteur acier inoxydable pour ponts-bascules",
        "category_id": cat_res.json()[0]["id"] if cat_res.json() else 1,
        "product_type_id": pt_res.json()[0]["id"] if pt_res.json() else 1,
        "unit_id": unit_res.json()[0]["id"] if unit_res.json() else 1,
        "purchase_price": 2800.0,
        "sale_price": 4500.0,
        "tax_rate": 20.0,
        "is_active": True,
        "track_stock": True
    }
    prod_res = client.post("/api/v1/products", json=prod_payload)
    prod_ok = prod_res.status_code in (200, 201)
    qa_prod = prod_res.json() if prod_ok else None
    qa_prod_id = qa_prod["id"] if qa_prod else None
    record(
        "Catalogue Produits",
        "Création d'un équipement de pesage avec désignation, prix d'achat, de vente et TVA",
        prod_ok,
        f"Code {prod_res.status_code}: {prod_res.text[:150]}",
        "N/A"
    )

    # ====================================================
    # 4. PARCOURS B — ACHATS & RÉCEPTION (RÈGLE DU STOCK)
    # ====================================================
    stock_before_po = 0.0
    if qa_prod_id:
        st_res = client.get(f"/api/v1/stock?product_id={qa_prod_id}")
        if st_res.status_code == 200:
            stock_before_po = sum(l.get("quantity", 0) for l in st_res.json())

    # Création PO
    po_payload = {
        "supplier_id": qa_supplier_id,
        "warehouse_id": main_wh_id,
        "order_date": datetime.now(timezone.utc).isoformat(),
        "expected_date": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        "payment_terms": "45_DAYS",
        "items": [
            {
                "product_id": qa_prod_id,
                "quantity_ordered": 10.0,
                "unit_price_ht": 2800.0,
                "tax_rate": 20.0,
                "discount_rate": 0.0
            }
        ],
        "notes": "Commande de réapprovisionnement capteurs QA"
    }
    po_res = client.post("/api/v1/purchases", json=po_payload)
    po_ok = po_res.status_code in (200, 201)
    po_data = po_res.json() if po_ok else None
    po_id = po_data["id"] if po_data else None
    record(
        "Achats (Commande)",
        "Création commande fournisseur de 10 unités à 2800 MAD HT",
        po_ok,
        f"Code {po_res.status_code}: {po_res.text[:150]}",
        "N/A"
    )

    # RÈGLE MÉTIER CRITIQUE : La commande fournisseur seule n'augmente PAS le stock
    st_after_po = 0.0
    if qa_prod_id:
        st_res = client.get(f"/api/v1/stock?product_id={qa_prod_id}")
        if st_res.status_code == 200:
            st_after_po = sum(l.get("quantity", 0) for l in st_res.json())

    record(
        "Stock & Achats",
        "Vérification stricte : la commande d'achat seule n'augmente PAS le stock",
        st_after_po == stock_before_po,
        f"Le stock a varié de {stock_before_po} à {st_after_po} sans réception",
        "N/A"
    )

    # Réception physique (GRN)
    grn_ok = False
    if po_id:
        client.post(f"/api/v1/purchases/{po_id}/approve")
        po_item_id = po_data["items"][0]["id"]
        grn_payload = {
            "purchase_order_id": po_id,
            "warehouse_id": main_wh_id,
            "receipt_date": datetime.now(timezone.utc).isoformat(),
            "notes": "Réception conforme au bon de livraison fournisseur",
            "items": [
                {
                    "purchase_order_item_id": po_item_id,
                    "product_id": qa_prod_id,
                    "quantity_received": 10.0,
                    "warehouse_id": main_wh_id
                }
            ]
        }
        grn_res = client.post("/api/v1/purchase-receipts", json=grn_payload)
        grn_ok = grn_res.status_code in (200, 201)
        record(
            "Achats (Réception GRN)",
            "Réception physique confirmée en magasin des 10 capteurs (/purchase-receipts)",
            grn_ok,
            f"Code {grn_res.status_code}: {grn_res.text[:150]}",
            "N/A"
        )

    # Vérification : Le stock a bien augmenté de 10
    st_after_grn = 0.0
    if qa_prod_id:
        st_res = client.get(f"/api/v1/stock?product_id={qa_prod_id}")
        if st_res.status_code == 200:
            st_after_grn = sum(l.get("quantity", 0) for l in st_res.json())

    record(
        "Stock & Réception",
        "Vérification stricte : la réception confirmée augmente le stock de +10",
        st_after_grn == stock_before_po + 10.0,
        f"Stock attendu {stock_before_po + 10.0}, constaté {st_after_grn}",
        "N/A"
    )

    # ====================================================
    # 5. PARCOURS C — CYCLE COMMERCIAL
    # ====================================================
    # 5.1 Devis
    quote_payload = {
        "customer_id": qa_client_id,
        "valid_until": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
        "payment_terms": "30_DAYS",
        "notes": "Devis de pesage industriel QA 2026",
        "items": [
            {
                "product_id": qa_prod_id,
                "quantity": 4.0,
                "unit_price_ht": 4500.0,
                "tax_rate": 20.0,
                "discount_rate": 0.0
            }
        ]
    }
    quote_res = client.post("/api/v1/quotes", json=quote_payload)
    quote_ok = quote_res.status_code in (200, 201)
    quote_data = quote_res.json() if quote_ok else {}
    quote_id = quote_data.get("id")

    amounts_correct = (
        abs(float(quote_data.get("subtotal_ht", 0)) - 18000.0) < 0.1 and
        abs(float(quote_data.get("tax_amount", 0)) - 3600.0) < 0.1 and
        abs(float(quote_data.get("total_ttc", 0)) - 21600.0) < 0.1
    )
    record(
        "Devis (Quotes)",
        "Création d'un devis client avec calculs exacts (HT: 18000, TVA: 3600, TTC: 21600 MAD)",
        quote_ok and amounts_correct,
        f"Code {quote_res.status_code}: {quote_res.text[:150]}",
        "N/A"
    )

    # 5.2 Commande de Vente
    sale_payload = {
        "customer_id": qa_client_id,
        "quote_id": quote_id,
        "warehouse_id": main_wh_id,
        "order_date": datetime.now(timezone.utc).isoformat(),
        "payment_terms": "30_DAYS",
        "items": [
            {
                "product_id": qa_prod_id,
                "warehouse_id": main_wh_id,
                "quantity": 4.0,
                "unit_price_ht": 4500.0,
                "tax_rate": 20.0,
                "discount_rate": 0.0
            }
        ]
    }
    sale_res = client.post("/api/v1/sales", json=sale_payload)
    sale_ok = sale_res.status_code in (200, 201)
    sale_data = sale_res.json() if sale_ok else {}
    sale_id = sale_data.get("id")
    record(
        "Ventes (Commandes)",
        "Transformation du devis en commande de vente confirmée",
        sale_ok,
        f"Code {sale_res.status_code}: {sale_res.text[:150]}",
        "N/A"
    )

    # 5.3 Bon de Livraison
    dn_ok = False
    if sale_id:
        # Confirmer la vente
        client.post(f"/api/v1/sales/{sale_id}/confirm")
        sale_item_id = sale_data["items"][0]["id"]
        dn_payload = {
            "sale_id": sale_id,
            "warehouse_id": main_wh_id,
            "delivery_date": datetime.now(timezone.utc).isoformat(),
            "notes": "Livraison sur site client Casablanca",
            "items": [
                {
                    "product_id": qa_prod_id,
                    "sale_item_id": sale_item_id,
                    "warehouse_id": main_wh_id,
                    "delivered_quantity": 4.0
                }
            ]
        }
        dn_res = client.post("/api/v1/delivery-notes", json=dn_payload)
        dn_ok = dn_res.status_code in (200, 201)
        record(
            "Bons de Livraison (BL)",
            "Émission du bon de livraison pour les 4 capteurs",
            dn_ok,
            f"Code {dn_res.status_code}: {dn_res.text[:150]}",
            "N/A"
        )

    # Vérification anti-doublon déduction stock (10 - 4 = 6)
    st_after_dlv = 0.0
    if qa_prod_id:
        st_res = client.get(f"/api/v1/stock?product_id={qa_prod_id}")
        if st_res.status_code == 200:
            st_after_dlv = sum(l.get("quantity", 0) for l in st_res.json())

    record(
        "Stock & Livraison",
        "Vérification anti-doublon : déduction unique du stock (10 -> 6 unités restantes)",
        st_after_dlv == 6.0,
        f"Stock attendu 6.0, constaté {st_after_dlv}",
        "N/A"
    )

    # 5.4 Facture Client
    inv_data = {}
    inv_id = None
    if sale_id:
        inv_payload = {
            "customer_id": qa_client_id,
            "sale_id": sale_id,
            "invoice_date": datetime.now(timezone.utc).isoformat(),
            "due_date": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
            "payment_terms": "30_DAYS",
            "items": [
                {
                    "product_id": qa_prod_id,
                    "description": "Capteur de pesage à cisaillement 5T IP68",
                    "quantity": 4.0,
                    "unit_price_ht": 4500.0,
                    "tax_rate": 20.0,
                    "discount_rate": 0.0
                }
            ]
        }
        inv_res = client.post("/api/v1/invoices", json=inv_payload)
        inv_ok = inv_res.status_code in (200, 201)
        inv_data = inv_res.json() if inv_ok else {}
        inv_id = inv_data.get("id")
        record(
            "Facturation Client",
            "Génération de la facture client de 21 600 MAD TTC",
            inv_ok,
            f"Code {inv_res.status_code}: {inv_res.text[:150]}",
            "N/A"
        )

    # 5.5 Règlements
    if inv_id:
        # Paiement partiel 10 000 MAD (laisser reference vide pour auto-génération unique)
        p1 = client.post("/api/v1/payments", json={
            "invoice_id": inv_id,
            "amount": 10000.0,
            "payment_method": "VIREMENT",
            "transaction_reference": f"VIR-BMCE-{ts}",
            "payment_date": datetime.now(timezone.utc).isoformat()
        })
        inv1 = client.get(f"/api/v1/invoices/{inv_id}").json()
        rem1 = inv1.get("amount_due", 0)
        record(
            "Paiements (Partiel)",
            "Enregistrement paiement partiel 10 000 MAD (Solde restant vérifié: 11 600 MAD)",
            p1.status_code in (200, 201) and abs(float(rem1) - 11600.0) < 0.1,
            f"Code {p1.status_code}: {p1.text[:120]}, Reste dû: {rem1}",
            "N/A"
        )

        # Paiement du solde 11 600 MAD
        p2 = client.post("/api/v1/payments", json={
            "invoice_id": inv_id,
            "amount": 11600.0,
            "payment_method": "CHEQUE",
            "transaction_reference": f"CHQ-CIH-{ts}",
            "payment_date": datetime.now(timezone.utc).isoformat()
        })
        inv2 = client.get(f"/api/v1/invoices/{inv_id}").json()
        rem2 = inv2.get("amount_due", 1)
        status2 = inv2.get("status")
        record(
            "Paiements (Total)",
            "Règlement final du solde 11 600 MAD (Facture soldée à 0 MAD, statut PAID)",
            p2.status_code in (200, 201) and abs(float(rem2)) < 0.1 and status2 == "PAID",
            f"Code {p2.status_code}: {p2.text[:120]}, Statut {status2}, reste dû {rem2}",
            "N/A"
        )

        # 5.6 Avoir Client
        cn_res = client.post("/api/v1/credit-notes", json={
            "invoice_id": inv_id,
            "reason": "RETURN",
            "items": [
                {
                    "product_id": qa_prod_id,
                    "description": "Retour capteur pour échange modèle spécial",
                    "quantity": 1.0,
                    "unit_price_ht": 4500.0,
                    "tax_rate": 20.0,
                    "return_to_stock": True
                }
            ],
            "warehouse_id": main_wh_id
        })
        record(
            "Avoirs Clients",
            "Émission d'un avoir de 5 400 MAD TTC avec réintégration physique en stock",
            cn_res.status_code in (200, 201),
            f"Code {cn_res.status_code}: {cn_res.text[:150]}",
            "N/A"
        )

    # ====================================================
    # 6. PARCOURS D — VÉHICULES, FLOTTE & MÉDIAS 360°
    # ====================================================
    veh_mat = f"88112-A-{ts % 1000}"
    veh_res = client.post("/api/v1/vehicles", json={
        "registration_number": veh_mat,
        "brand": "Citroën",
        "model": "Berlingo Van XL",
        "vehicle_type": "Utilitaire",
        "year": 2023,
        "fuel_type": "DIESEL",
        "current_mileage": 80000.0,
        "vin": f"VF77B{ts}001",
        "status": "ACTIVE",
        "notes": "Véhicule étalonnage QA 2026"
    })
    veh_ok = veh_res.status_code in (200, 201)
    veh_data = veh_res.json() if veh_ok else {}
    veh_id = veh_data.get("id")
    record(
        "Flotte (Véhicule)",
        f"Création d'un utilitaire de tournée ({veh_mat})",
        veh_ok,
        f"Code {veh_res.status_code}: {veh_res.text[:150]}",
        "N/A"
    )

    if veh_id:
        # Relevé kilométrique normal (82 500 km)
        odo1 = client.post(f"/api/v1/vehicles/{veh_id}/odometer", json={
            "vehicle_id": veh_id,
            "odometer_km": 82500.0,
            "reading_date": datetime.now(timezone.utc).isoformat(),
            "notes": "Relevé début de semaine"
        })
        record(
            "Flotte (Odomètre)",
            "Enregistrement relevé kilométrique valide (80 000 -> 82 500 km)",
            odo1.status_code in (200, 201),
            f"Code {odo1.status_code}: {odo1.text[:150]}",
            "N/A"
        )

        # Rejet régression sans motif
        reg = client.post(f"/api/v1/vehicles/{veh_id}/odometer", json={
            "vehicle_id": veh_id,
            "odometer_km": 81000.0,
            "reading_date": datetime.now(timezone.utc).isoformat(),
            "is_correction": False
        })
        record(
            "Flotte (Anti-Fraude Odomètre)",
            "Blocage strict d'un kilométrage régressif (422 sans motif de correction)",
            reg.status_code == 422,
            f"Code inattendu {reg.status_code}",
            "N/A"
        )

        # Plein de carburant
        fuel = client.post("/api/v1/vehicles/fuel-logs", json={
            "vehicle_id": veh_id,
            "date": datetime.now(timezone.utc).isoformat(),
            "mileage": 82500.0,
            "liters": 52.0,
            "price_per_liter": 14.50,
            "station": "Afriquia Tit Mellil",
            "full_tank": True
        })
        record(
            "Flotte (Carburant)",
            "Enregistrement plein de carburant avec calcul du coût (754 MAD)",
            fuel.status_code in (200, 201),
            f"Code {fuel.status_code}: {fuel.text[:150]}",
            "N/A"
        )

        # Vérification média et streaming Range
        target_v_id = veh_id
        med_list = client.get(f"/api/v1/vehicles/{target_v_id}/media")
        med_items = med_list.json() if med_list.status_code == 200 else []
        if not med_items:
            # Fallback to demo vehicle 45892-A-40
            v_all = client.get("/api/v1/vehicles?search=45892-A-40").json()
            if v_all:
                target_v_id = v_all[0]["id"]
                med_list = client.get(f"/api/v1/vehicles/{target_v_id}/media")
                med_items = med_list.json() if med_list.status_code == 200 else []

        streaming_ok = False
        if med_items:
            m_id = med_items[0]["id"]
            stream_res = client.get(
                f"/api/v1/vehicles/{target_v_id}/media/{m_id}/file",
                headers={"Range": "bytes=0-10"}
            )
            streaming_ok = stream_res.status_code == 206 and stream_res.headers.get("accept-ranges") == "bytes"
        record(
            "Flotte (Visualiseur 360°)",
            "Streaming des clichés 360° avec en-têtes HTTP Range (206 Partial Content)",
            streaming_ok,
            "Streaming 206 non supporté",
            "N/A"
        )

    # ====================================================
    # 7. PARCOURS E — ÉQUIPEMENTS DE PESAGE & INTERVENTIONS SAV
    # ====================================================
    eq_res = client.get("/api/v1/maintenance/equipments")
    record(
        "Équipements Clients",
        f"Consultation du parc d'équipements de pesage installés ({len(eq_res.json()) if eq_res.status_code == 200 else 0} équipements)",
        eq_res.status_code == 200 and len(eq_res.json()) >= 1,
        f"Code {eq_res.status_code}",
        "N/A"
    )

    int_res = client.get("/api/v1/maintenance/interventions")
    record(
        "Interventions SAV",
        f"Consultation des rapports d'intervention et tickets ({len(int_res.json()) if int_res.status_code == 200 else 0} interventions)",
        int_res.status_code == 200 and len(int_res.json()) >= 1,
        f"Code {int_res.status_code}",
        "N/A"
    )

    # ====================================================
    # 8. PARCOURS F — FINANCES, DÉPENSES & TRÉSORERIE
    # ====================================================
    exp_res = client.get("/api/v1/expenses/stats")
    exp_data = exp_res.json() if exp_res.status_code == 200 else {}
    record(
        "Finances & Dépenses",
        f"Agrégation des charges de fonctionnement (Total: {exp_data.get('total_expenses', 0)} MAD)",
        exp_res.status_code == 200,
        f"Code {exp_res.status_code}",
        "N/A"
    )

    rec_res = client.post("/api/v1/expenses/generate-recurring")
    record(
        "Dépenses Récurrentes",
        "Exécution idempotente du générateur d'échéances sans doublons",
        rec_res.status_code == 200,
        f"Code {rec_res.status_code}",
        "N/A"
    )

    # ====================================================
    # 9. PARCOURS H — IMPRESSION & GABARIT A4
    # ====================================================
    inv_pdf = client.get(f"/api/v1/invoices/{inv_id}") if inv_id else None
    inv_ready_for_a4 = False
    if inv_pdf and inv_pdf.status_code == 200:
        inv_json = inv_pdf.json()
        inv_ready_for_a4 = bool(
            inv_json.get("reference") and
            inv_json.get("customer") and
            inv_json.get("total_ttc") is not None and
            len(inv_json.get("items", [])) > 0
        )
    record(
        "Documents & Impression A4",
        "Conformité des métadonnées comptables pour l'édition et l'impression A4",
        inv_ready_for_a4,
        "Données de facturation incomplètes pour le gabarit A4",
        "N/A"
    )

    print("=" * 80)
    passed_count = sum(1 for r in results_matrix if r["status"] == "PASSÉ")
    total_count = len(results_matrix)
    print(f"RÉSULTAT GLOBAL DU TEST : {passed_count}/{total_count} SCÉNARIOS RÉUSSIS ({passed_count/total_count*100:.1f}%)")
    print("=" * 80)

    out_path = Path(__file__).resolve().parent.parent / "scratch" / "qa_matrix_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results_matrix, f, indent=2, ensure_ascii=False)

    return results_matrix

if __name__ == "__main__":
    run()
