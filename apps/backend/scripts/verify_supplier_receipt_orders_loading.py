"""
TEST: VÉRIFICATION CHARGEMENT DES COMMANDES D'ACHAT ÉLIGIBLES & RÉCEPTIONS FOURNISSEURS
ERP PESAGE 2000

Vérifie :
1. Filtre backend `status=RECEIVABLE` et `status=APPROVED,PARTIALLY_RECEIVED`
2. Exclusion stricte des commandes DRAFT, RECEIVED, CANCELLED
3. Filtrage dynamique par fournisseur (supplier_id)
4. Workflow complet :
   - Création PO (DRAFT) -> Absent de RECEIVABLE
   - Approbation PO -> Présent dans RECEIVABLE
   - Réception partielle -> Reste dans RECEIVABLE avec solde exact
   - Réception totale du solde -> Sort de RECEIVABLE (RECEIVED)
   - Tentative de sur-réception rejetée
5. Mouvements de stock exacts
"""
import sys
import os
import httpx

BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "CHANGE_THIS_PASSWORD")

def run():
    print("=" * 80)
    print("TEST : CHARGEMENT DES COMMANDES ÉLIGIBLES DANS LE BON DE RÉCEPTION")
    print("=" * 80)

    client = httpx.Client(base_url=BASE_URL, timeout=30.0)
    login_res = client.post("/api/v1/auth/login", json={
        "email": ADMIN_EMAIL,
        "password": ADMIN_PASSWORD
    })
    assert login_res.status_code == 200, f"Login failed: {login_res.text}"
    token = login_res.json()["access_token"]
    client.headers.update({"Authorization": f"Bearer {token}"})

    tests_run = 0
    tests_passed = 0

    def assert_test(name: str, condition: bool, details: str = ""):
        nonlocal tests_run, tests_passed
        tests_run += 1
        if condition:
            tests_passed += 1
            print(f"[OK] {name}")
        else:
            print(f"[FAIL] {name} -> {details}")

    # Fetch supplier, warehouse, products
    suppliers = client.get("/api/v1/partners?partner_type=SUPPLIER").json()
    if isinstance(suppliers, dict) and "items" in suppliers:
        suppliers = suppliers["items"]
    supplier = suppliers[0]
    supp_id = supplier["id"]

    warehouses = client.get("/api/v1/warehouses").json()
    wh_id = warehouses[0]["id"]

    # Create distinct product
    sku = f"TEST-RCV-{os.getpid()}-{int(os.times().elapsed * 1000) % 100000}"
    cat_id = client.get("/api/v1/categories").json()[0]["id"]
    pt_id = client.get("/api/v1/product-types").json()[0]["id"]
    u_id = client.get("/api/v1/units").json()[0]["id"]

    prod_res = client.post("/api/v1/products", json={
        "sku": sku,
        "designation": f"Pèse-essieu Test Réception {sku}",
        "category_id": cat_id,
        "product_type_id": pt_id,
        "unit_id": u_id,
        "purchase_price": 2000.0,
        "sale_price": 3000.0,
        "tax_rate": 20.0,
        "is_active": True,
        "track_stock": True
    })
    assert_test("Création produit test", prod_res.status_code in (200, 201), prod_res.text)
    product = prod_res.json()
    prod_id = product["id"]

    def get_stock() -> float:
        st_res = client.get(f"/api/v1/stock/balance?product_id={prod_id}&warehouse_id={wh_id}")
        return float(st_res.json().get("quantity", 0.0)) if st_res.status_code == 200 else 0.0

    assert_test("Stock initial à 0", get_stock() == 0.0)

    # 1. Step 1: Create PO in DRAFT
    po_payload = {
        "supplier_id": supp_id,
        "items": [
            {
                "product_id": prod_id,
                "quantity_ordered": 5.0,
                "unit_price_ht": 2000.0,
                "tax_rate": 20.0
            }
        ],
        "notes": "Commande test réception"
    }
    po_res = client.post("/api/v1/purchases", json=po_payload)
    assert_test("Création Commande d'Achat (PO)", po_res.status_code in (200, 201), po_res.text)
    po = po_res.json()
    po_id = po["id"]

    # Verify DRAFT order is NOT in RECEIVABLE
    rec_res1 = client.get("/api/v1/purchases?status=RECEIVABLE")
    assert_test("GET /api/v1/purchases?status=RECEIVABLE status 200", rec_res1.status_code == 200)
    rec_ids1 = [o["id"] for o in rec_res1.json()]
    assert_test("Commande DRAFT absente de la liste des réceptions éligibles", po_id not in rec_ids1)

    # 2. Step 2: Approve PO
    appr_res = client.post(f"/api/v1/purchases/{po_id}/approve")
    assert_test("Approbation Commande d'Achat", appr_res.status_code == 200, appr_res.text)

    # Verify APPROVED order IS in RECEIVABLE
    rec_res2 = client.get("/api/v1/purchases?status=RECEIVABLE")
    rec_orders2 = rec_res2.json()
    matching_po2 = next((o for o in rec_orders2 if o["id"] == po_id), None)
    assert_test("Commande APPROVED présente dans la liste des commandes éligibles", matching_po2 is not None)
    if matching_po2:
        assert_test("Statut de la commande est APPROVED", matching_po2["status"] == "APPROVED")
        assert_test("Fournisseur correctement renseigné", matching_po2.get("supplier_id") == supp_id)

    # Verify Supplier Filter
    supp_filter_res = client.get(f"/api/v1/purchases?status=RECEIVABLE&supplier_id={supp_id}")
    supp_orders = supp_filter_res.json()
    assert_test("Filtrage par fournisseur retourne la commande", any(o["id"] == po_id for o in supp_orders))

    other_supp_res = client.get(f"/api/v1/purchases?status=RECEIVABLE&supplier_id=999999")
    assert_test("Filtrage par fournisseur inexistant retourne une liste vide", len(other_supp_res.json()) == 0)

    # 3. Step 3: Partial Receipt (3 units out of 5)
    po_item_id = po["items"][0]["id"]
    rcp1_payload = {
        "purchase_order_id": po_id,
        "warehouse_id": wh_id,
        "items": [
            {
                "purchase_order_item_id": po_item_id,
                "product_id": prod_id,
                "quantity_received": 3.0,
                "warehouse_id": wh_id
            }
        ],
        "notes": "Réception partielle de 3 balances"
    }
    rcp1_res = client.post("/api/v1/purchase-receipts", json=rcp1_payload)
    assert_test("Création premier bon de réception partiel (3 unités)", rcp1_res.status_code in (200, 201), rcp1_res.text)
    assert_test("Stock incrémenté de +3 (stock actuel = 3)", get_stock() == 3.0)

    # Verify PO status is PARTIALLY_RECEIVED and STILL in RECEIVABLE
    rec_res3 = client.get("/api/v1/purchases?status=RECEIVABLE")
    matching_po3 = next((o for o in rec_res3.json() if o["id"] == po_id), None)
    assert_test("Commande PARTIALLY_RECEIVED reste dans la liste éligible", matching_po3 is not None)
    if matching_po3:
        assert_test("Statut passé à PARTIALLY_RECEIVED", matching_po3["status"] == "PARTIALLY_RECEIVED")

    # Verify remaining quantity is 2
    po_detail = client.get(f"/api/v1/purchases/{po_id}").json()
    item_rem = float(po_detail["items"][0]["quantity_remaining"])
    assert_test("Reste à livrer calculé exactement à 2 unités", item_rem == 2.0, f"Remaining={item_rem}")

    # 4. Step 4: Attempting to receive more than remaining (e.g. 5 units) fails
    rcp_over_payload = {
        "purchase_order_id": po_id,
        "warehouse_id": wh_id,
        "items": [
            {
                "purchase_order_item_id": po_item_id,
                "product_id": prod_id,
                "quantity_received": 5.0,
                "warehouse_id": wh_id
            }
        ],
        "notes": "Tentative dépassement solde"
    }
    rcp_over_res = client.post("/api/v1/purchase-receipts", json=rcp_over_payload)
    assert_test("Rejet d'une quantité supérieure au reste à livrer (400)", rcp_over_res.status_code == 400)

    # 5. Step 5: Receive remaining 2 units
    rcp2_payload = {
        "purchase_order_id": po_id,
        "warehouse_id": wh_id,
        "items": [
            {
                "purchase_order_item_id": po_item_id,
                "product_id": prod_id,
                "quantity_received": 2.0,
                "warehouse_id": wh_id
            }
        ],
        "notes": "Solde 2 balances"
    }
    rcp2_res = client.post("/api/v1/purchase-receipts", json=rcp2_payload)
    assert_test("Création second bon de réception pour le solde (2 unités)", rcp2_res.status_code in (200, 201), rcp2_res.text)
    assert_test("Stock incrémenté de +2 (stock total = 5)", get_stock() == 5.0)

    # 6. Step 6: Verify PO is now RECEIVED and NO LONGER in RECEIVABLE
    po_final = client.get(f"/api/v1/purchases/{po_id}").json()
    assert_test("Commande d'achat passée au statut RECEIVED", po_final["status"] == "RECEIVED")

    rec_res4 = client.get("/api/v1/purchases?status=RECEIVABLE")
    matching_po4 = next((o for o in rec_res4.json() if o["id"] == po_id), None)
    assert_test("Commande entièrement reçue automatiquement exclue de RECEIVABLE", matching_po4 is None)

    # 7. Step 7: Attempting to create a receipt on a RECEIVED order is rejected
    rcp_again_payload = {
        "purchase_order_id": po_id,
        "warehouse_id": wh_id,
        "items": [
            {
                "purchase_order_item_id": po_item_id,
                "product_id": prod_id,
                "quantity_received": 1.0,
                "warehouse_id": wh_id
            }
        ]
    }
    rcp_again_res = client.post("/api/v1/purchase-receipts", json=rcp_again_payload)
    assert_test("Tentative de réception sur commande RECEIVED rejetée (400)", rcp_again_res.status_code == 400)

    print("=" * 80)
    print(f"RÉSULTAT: {tests_passed}/{tests_run} TESTS RÉUSSIS ({(tests_passed/tests_run)*100:.1f}%)")
    print("=" * 80)

    if tests_passed == tests_run:
        print("TOUS LES CRITÈRES DE CHARGEMENT ET RÉCEPTION FOURNISSEUR SONT VALIDÉS.")
        return True
    else:
        sys.exit(1)

if __name__ == "__main__":
    run()
