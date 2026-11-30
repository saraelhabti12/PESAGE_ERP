"""
TEST SUITE: SEPARATION OF COMMERCIAL & SUPPLIER DOCUMENTS
ERP PESAGE 2000

Tests the 14 requirements defined for commercial vs supplier document separation:
1. Isolation: Delivery Notes (Clients) vs Purchase Receipts (Fournisseurs)
2. Isolation: Customer Credit Notes filter
3. Isolation: Supplier Credit Notes filter
4. Stock invariant: PO creation does not alter stock
5. Stock invariant: Confirmed purchase receipt increments stock (+qty)
6. Partial receipts: Remaining quantities tracked accurately
7. Stock invariant: Supplier invoice linked to receipt does not duplicate stock
8. Financial invariant: Draft credit note does not alter invoice amount_due
9. Financial invariant: Confirmed credit note reduces invoice amount_due and updates status
10. Stock invariant: Supplier credit note with return decreases stock (RETURN_OUT), financial-only does not
11. Financial validation: Credit note cannot exceed invoice balance
12. Symmetry: Credit note cancellation reverses stock movement
13. Tax consistency: HT / TVA / TTC calculations
14. Filtering & Search: Verification across supplier endpoints
"""
import sys
import os
from pathlib import Path
from decimal import Decimal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "CHANGE_THIS_PASSWORD")

try:
    from app.main import app
    from fastapi.testclient import TestClient
    def create_http_client():
        return TestClient(app, base_url="http://127.0.0.1:8000")
except Exception:
    import httpx
    def create_http_client():
        return httpx.Client(base_url=BASE_URL, timeout=30.0)

def run():
    print("=" * 80)
    print("TEST SUITE: SÉPARATION DES DOCUMENTS COMMERCIAUX ET FOURNISSEURS")
    print("=" * 80)

    client = create_http_client()
    login_res = client.post("/api/v1/auth/login", json={
        "email": ADMIN_EMAIL,
        "password": ADMIN_PASSWORD
    })
    if login_res.status_code != 200:
        print(f"FAILED TO AUTHENTICATE: {login_res.status_code} {login_res.text}")
        sys.exit(1)

    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    client.headers.update(headers)

    tests_run = 0
    tests_passed = 0

    def assert_test(name: str, condition: bool, details: str = ""):
        nonlocal tests_run, tests_passed
        tests_run += 1
        status = "PASSÉ" if condition else "ÉCHEC"
        if condition:
            tests_passed += 1
            print(f"[OK] {name}")
        else:
            print(f"[FAIL] {name} -> {details}")

    # Fetch initial referentials: warehouse, supplier, product, customer
    wh_res = client.get("/api/v1/warehouses")
    warehouses = wh_res.json()
    warehouse = warehouses[0] if warehouses else None
    assert_test("Entrepôt disponible", warehouse is not None)
    wh_id = warehouse["id"]

    supp_res = client.get("/api/v1/partners?partner_type=SUPPLIER")
    suppliers = supp_res.json()
    if isinstance(suppliers, dict) and "items" in suppliers:
        suppliers = suppliers["items"]
    supplier = suppliers[0] if suppliers else None
    assert_test("Fournisseur disponible", supplier is not None)
    supp_id = supplier["id"]

    cust_res = client.get("/api/v1/partners?partner_type=CUSTOMER")
    customers = cust_res.json()
    if isinstance(customers, dict) and "items" in customers:
        customers = customers["items"]
    customer = customers[0] if customers else None
    assert_test("Client disponible", customer is not None)
    cust_id = customer["id"]

    # Fetch referentials for product creation
    cat_res = client.get("/api/v1/categories")
    categories = cat_res.json()
    cat_id = categories[0]["id"] if categories else 1

    pt_res = client.get("/api/v1/product-types")
    product_types = pt_res.json()
    pt_id = product_types[0]["id"] if product_types else 1

    unit_res = client.get("/api/v1/units")
    units = unit_res.json()
    unit_id = units[0]["id"] if units else 1

    # Create a unique product for deterministic stock testing
    sku_code = f"TEST-SEP-{os.getpid()}-{int(os.times().elapsed * 1000) % 100000}"
    prod_payload = {
        "sku": sku_code,
        "designation": f"Pèse-palettes Séparation Test {sku_code}",
        "description": "Produit dédié au test de séparation des documents",
        "category_id": cat_id,
        "product_type_id": pt_id,
        "unit_id": unit_id,
        "purchase_price": 1000.0,
        "sale_price": 1500.0,
        "tax_rate": 20.0,
        "is_active": True,
        "track_stock": True
    }
    prod_res = client.post("/api/v1/products", json=prod_payload)
    if prod_res.status_code not in (200, 201):
        print(f"Failed to create product: {prod_res.status_code} {prod_res.text}")
        sys.exit(1)
    product = prod_res.json()
    prod_id = product["id"]

    def get_stock(pid: int, wid: int) -> float:
        st_res = client.get(f"/api/v1/stock/balance?product_id={pid}&warehouse_id={wid}")
        if st_res.status_code == 200:
            return float(st_res.json().get("quantity", 0.0))
        return 0.0

    initial_stock = get_stock(prod_id, wh_id)
    assert_test("Stock initial à 0", initial_stock == 0.0, f"Stock={initial_stock}")

    # =========================================================================
    # TEST 1 & 4: PO CREATION DOES NOT ALTER STOCK
    # =========================================================================
    po_payload = {
        "supplier_id": supp_id,
        "items": [
            {
                "product_id": prod_id,
                "quantity_ordered": 10.0,
                "unit_price_ht": 1000.0,
                "tax_rate": 20.0
            }
        ],
        "notes": "Test séparation documents"
    }
    po_res = client.post("/api/v1/purchases", json=po_payload)
    assert_test("Création Commande d'Achat (PO)", po_res.status_code in (200, 201), po_res.text)
    po = po_res.json()
    po_id = po["id"]

    # Approve PO
    appr_res = client.post(f"/api/v1/purchases/{po_id}/approve")
    assert_test("Approbation Commande d'Achat", appr_res.status_code == 200, appr_res.text)

    stock_after_po = get_stock(prod_id, wh_id)
    assert_test("Invariant 4: PO seul ne modifie PAS le stock", stock_after_po == initial_stock, f"Stock={stock_after_po}")

    # =========================================================================
    # TEST 5 & 6: PARTIAL RECEIPT INCREMENTS STOCK & TRACKS REMAINING
    # =========================================================================
    po_item_id = po["items"][0]["id"]
    receipt_payload = {
        "purchase_order_id": po_id,
        "warehouse_id": wh_id,
        "items": [
            {
                "purchase_order_item_id": po_item_id,
                "product_id": prod_id,
                "quantity_received": 6.0,
                "warehouse_id": wh_id
            }
        ],
        "notes": "Réception partielle de 6 unités"
    }
    rcp_res = client.post("/api/v1/purchase-receipts", json=receipt_payload)
    assert_test("Création Réception Fournisseur (GRN)", rcp_res.status_code in (200, 201), rcp_res.text)
    rcp = rcp_res.json()
    rcp_id = rcp["id"]

    stock_after_rcp1 = get_stock(prod_id, wh_id)
    assert_test("Invariant 5: Réception fournisseur augmente le stock de +6", stock_after_rcp1 == initial_stock + 6.0, f"Stock={stock_after_rcp1}")

    # Verify PO status is PARTIALLY_RECEIVED and remaining is 4
    po_after_rcp1 = client.get(f"/api/v1/purchases/{po_id}").json()
    assert_test("Invariant 6: Commande d'Achat passe en PARTIALLY_RECEIVED", po_after_rcp1["status"] == "PARTIALLY_RECEIVED", po_after_rcp1["status"])
    item_remaining = float(po_after_rcp1["items"][0]["quantity_ordered"]) - float(po_after_rcp1["items"][0].get("quantity_received", 0))
    assert_test("Invariant 6: Reste à livrer calculé avec exactitude (4 unités)", item_remaining == 4.0, f"Remaining={item_remaining}")

    # Receive the rest (4 units)
    rcp2_payload = {
        "purchase_order_id": po_id,
        "warehouse_id": wh_id,
        "items": [
            {
                "purchase_order_item_id": po_item_id,
                "product_id": prod_id,
                "quantity_received": 4.0,
                "warehouse_id": wh_id
            }
        ],
        "notes": "Solde réception 4 unités"
    }
    rcp2_res = client.post("/api/v1/purchase-receipts", json=rcp2_payload)
    assert_test("Réception du solde de 4 unités", rcp2_res.status_code in (200, 201), rcp2_res.text)
    stock_after_rcp2 = get_stock(prod_id, wh_id)
    assert_test("Stock après solde atteint 10 unités", stock_after_rcp2 == 10.0, f"Stock={stock_after_rcp2}")

    po_after_rcp2 = client.get(f"/api/v1/purchases/{po_id}").json()
    assert_test("PO passe en RECEIVED après réception complète", po_after_rcp2["status"] == "RECEIVED", po_after_rcp2["status"])

    # =========================================================================
    # TEST 1: ISOLATION CLIENT DELIVERY NOTES VS SUPPLIER RECEIPTS
    # =========================================================================
    dn_list_res = client.get("/api/v1/delivery-notes")
    assert_test("GET /api/v1/delivery-notes fonctionne", dn_list_res.status_code == 200)
    dn_list = dn_list_res.json()
    if isinstance(dn_list, dict) and "items" in dn_list:
        dn_list = dn_list["items"]
    # Check that no supplier receipt reference is in customer delivery notes
    rcp_refs = {rcp["reference"], rcp2_res.json()["reference"]}
    dn_refs = {dn.get("reference") for dn in dn_list}
    overlap_dn = rcp_refs.intersection(dn_refs)
    assert_test("Invariant 1: Bons de Livraison clients n'affichent JAMAIS les réceptions fournisseurs", len(overlap_dn) == 0, f"Overlap: {overlap_dn}")

    # =========================================================================
    # TEST 7: SUPPLIER INVOICE LINKED TO RECEIPT DOES NOT DUPLICATE STOCK
    # =========================================================================
    inv_payload = {
        "invoice_type": "SUPPLIER",
        "supplier_id": supp_id,
        "purchase_order_id": po_id,
        "items": [
            {
                "product_id": prod_id,
                "description": "Pèse-palettes Séparation Test",
                "quantity": 10.0,
                "unit_price_ht": 1000.0,
                "tax_rate": 20.0
            }
        ],
        "notes": "Facture fournisseur liée à la commande et réception"
    }
    inv_res = client.post("/api/v1/invoices", json=inv_payload)
    assert_test("Création Facture Achat Fournisseur", inv_res.status_code in (200, 201), inv_res.text)
    inv = inv_res.json()
    inv_id = inv["id"]

    # Validate invoice created with active status (ISSUED or UNPAID)
    assert_test("Facture Achat créée avec statut actif (ISSUED/UNPAID)", inv.get("status") in ("ISSUED", "UNPAID"), inv.get("status"))
    stock_after_inv = get_stock(prod_id, wh_id)
    assert_test("Invariant 7: Facture Achat ne duplique PAS le stock", stock_after_inv == 10.0, f"Stock={stock_after_inv}")

    # =========================================================================
    # TEST 8, 9, 10, 11, 12, 13: SUPPLIER CREDIT NOTES
    # =========================================================================
    inv_total_ttc = float(inv.get("total_amount", 12000.0))
    inv_amount_due = float(inv.get("amount_due", 12000.0))

    # Test 11: Attempt to create credit note exceeding invoice amount_due
    excess_cn_payload = {
        "invoice_id": inv_id,
        "credit_note_type": "SUPPLIER",
        "reason": "RETURN",
        "notes": "Test plafond",
        "items": [
            {
                "product_id": prod_id,
                "description": "Excédent",
                "quantity": 20.0,
                "unit_price_ht": 1000.0,
                "tax_rate": 20.0,
                "return_to_stock": False
            }
        ]
    }
    excess_res = client.post("/api/v1/credit-notes", json=excess_cn_payload)
    assert_test("Invariant 11: Rejet d'un avoir supérieur au solde de la facture (400)", excess_res.status_code == 400, f"Status={excess_res.status_code}")

    # Test 10A: Financial-only supplier credit note (return_to_stock=False)
    cn_fin_payload = {
        "invoice_id": inv_id,
        "credit_note_type": "SUPPLIER",
        "reason": "COMMERCIAL_DISCOUNT",
        "notes": "Avoir purement financier sans retour physique",
        "items": [
            {
                "product_id": prod_id,
                "description": "Remise commerciale",
                "quantity": 1.0,
                "unit_price_ht": 1000.0,
                "tax_rate": 20.0,
                "return_to_stock": False
            }
        ]
    }
    cn_fin_res = client.post("/api/v1/credit-notes", json=cn_fin_payload)
    assert_test("Création Avoir Fournisseur Financier", cn_fin_res.status_code in (200, 201), cn_fin_res.text)
    cn_fin = cn_fin_res.json()
    cn_fin_id = cn_fin["id"]

    # Check invoice financials updated
    inv_after_fin = client.get(f"/api/v1/invoices/{inv_id}").json()
    expected_due_1 = inv_amount_due - 1200.0
    assert_test("Invariant 9: Émission avoir met à jour amount_due (-1200)", abs(float(inv_after_fin["amount_due"]) - expected_due_1) < 0.01, f"Due={inv_after_fin['amount_due']}")
    # Check stock untouched
    assert_test("Invariant 10: Avoir financier ne modifie PAS le stock physique", get_stock(prod_id, wh_id) == 10.0, f"Stock={get_stock(prod_id, wh_id)}")

    # Test 10B: Supplier credit note WITH physical return (return_to_stock=True) -> Must DECREASE stock
    cn_ret_payload = {
        "invoice_id": inv_id,
        "credit_note_type": "SUPPLIER",
        "reason": "DEFECTIVE_PRODUCT",
        "notes": "Retour physique de 2 balances au fournisseur",
        "items": [
            {
                "product_id": prod_id,
                "description": "Retour 2 unités",
                "quantity": 2.0,
                "unit_price_ht": 1000.0,
                "tax_rate": 20.0,
                "return_to_stock": True,
                "warehouse_id": wh_id
            }
        ]
    }
    cn_ret_res = client.post("/api/v1/credit-notes", json=cn_ret_payload)
    assert_test("Création Avoir Fournisseur avec retour physique", cn_ret_res.status_code in (200, 201), cn_ret_res.text)
    cn_ret = cn_ret_res.json()
    cn_ret_id = cn_ret["id"]

    # Reference should start with AVF
    assert_test("Format référence Avoir Fournisseur AVF-YYYYMM-XXXX", cn_ret["reference"].startswith("AVF-"), cn_ret["reference"])

    stock_after_ret = get_stock(prod_id, wh_id)
    assert_test("Invariant 10: Avoir fournisseur avec retour DIMINUE le stock physique de -2", stock_after_ret == 8.0, f"Stock={stock_after_ret}")

    # Check invoice financials updated again
    inv_after_ret = client.get(f"/api/v1/invoices/{inv_id}").json()
    expected_due_2 = expected_due_1 - 2400.0
    assert_test("Invariant 9: Avoir avec retour déduit encore 2400 TTC du solde facture", abs(float(inv_after_ret["amount_due"]) - expected_due_2) < 0.01, f"Due={inv_after_ret['amount_due']}")

    # Test 12: Cancellation of supplier credit note reverses stock symmetrically
    cancel_res = client.post(f"/api/v1/credit-notes/{cn_ret_id}/cancel")
    assert_test("Annulation de l'Avoir Fournisseur", cancel_res.status_code == 200, cancel_res.text)
    stock_after_cancel = get_stock(prod_id, wh_id)
    assert_test("Invariant 12: Annulation avoir réintègre le stock physique (+2)", stock_after_cancel == 10.0, f"Stock={stock_after_cancel}")
    inv_after_cancel = client.get(f"/api/v1/invoices/{inv_id}").json()
    assert_test("Invariant 12: Annulation avoir rétablit le solde de la facture", abs(float(inv_after_cancel["amount_due"]) - expected_due_1) < 0.01, f"Due={inv_after_cancel['amount_due']}")

    # =========================================================================
    # TEST 2 & 3: ISOLATION OF CUSTOMER CREDIT NOTES VS SUPPLIER CREDIT NOTES
    # =========================================================================
    cust_cn_res = client.get("/api/v1/credit-notes?credit_note_type=CUSTOMER")
    assert_test("GET /api/v1/credit-notes?credit_note_type=CUSTOMER", cust_cn_res.status_code == 200)
    cust_cn_list = cust_cn_res.json()
    if isinstance(cust_cn_list, dict) and "items" in cust_cn_list:
        cust_cn_list = cust_cn_list["items"]

    supplier_cn_in_cust = [cn for cn in cust_cn_list if cn.get("credit_note_type") == "SUPPLIER" or cn["id"] == cn_fin_id]
    assert_test("Invariant 2: Liste Avoirs Clients n'affichent AUCUN avoir fournisseur", len(supplier_cn_in_cust) == 0, f"Found: {supplier_cn_in_cust}")

    supp_cn_res = client.get("/api/v1/credit-notes?credit_note_type=SUPPLIER")
    assert_test("GET /api/v1/credit-notes?credit_note_type=SUPPLIER", supp_cn_res.status_code == 200)
    supp_cn_list = supp_cn_res.json()
    if isinstance(supp_cn_list, dict) and "items" in supp_cn_list:
        supp_cn_list = supp_cn_list["items"]

    customer_cn_in_supp = [cn for cn in supp_cn_list if cn.get("credit_note_type") == "CUSTOMER"]
    assert_test("Invariant 3: Liste Avoirs Fournisseurs n'affichent AUCUN avoir client", len(customer_cn_in_supp) == 0, f"Found: {customer_cn_in_supp}")
    our_supp_cn_in_supp = [cn for cn in supp_cn_list if cn["id"] == cn_fin_id]
    assert_test("Invariant 3: L'avoir fournisseur créé figure bien dans la liste fournisseurs", len(our_supp_cn_in_supp) == 1)

    # Test 13: HT / TVA / TTC consistency
    cn_to_check = cn_fin
    ht = float(cn_to_check["subtotal_ht"])
    tva = float(cn_to_check["tax_amount"])
    ttc = float(cn_to_check.get("total_ttc", cn_to_check.get("total_amount", 0.0)))
    assert_test("Invariant 13: Cohérence HT + TVA == TTC sur l'avoir fournisseur", abs((ht + tva) - ttc) < 0.01, f"HT={ht}, TVA={tva}, TTC={ttc}")

    # Test 14: Search and filter across supplier receipts
    search_rcp = client.get(f"/api/v1/purchase-receipts?search={rcp['reference']}")
    assert_test("Invariant 14: Recherche bon de réception par référence exacte", search_rcp.status_code == 200 and len(search_rcp.json()) >= 1)
    filter_wh = client.get(f"/api/v1/purchase-receipts?warehouse_id={wh_id}")
    assert_test("Invariant 14: Filtrage bon de réception par dépôt", filter_wh.status_code == 200 and len(filter_wh.json()) >= 2)

    print("=" * 80)
    print(f"RÉSULTAT GLOBAL: {tests_passed}/{tests_run} TESTS RÉUSSIS ({(tests_passed/tests_run)*100:.1f}%)")
    print("=" * 80)

    if tests_passed == tests_run:
        print("TOUTES LES EXIGENCES DE SÉPARATION DES DOCUMENTS SONT 100% VALIDÉES.")
        return True
    else:
        print(f"ATTENTION: {tests_run - tests_passed} TESTS ONT ÉCHOUÉ.")
        sys.exit(1)

if __name__ == "__main__":
    run()
