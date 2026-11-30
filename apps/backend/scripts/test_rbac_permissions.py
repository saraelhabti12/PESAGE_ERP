"""
RBAC & Permissions Automated Test Script for PESAGE ERP
Tests strict enforcement of permissions across 4 key roles:
- ADMIN (Full bypass)
- COMMERCIAL (Sales & Quotes, blocked from purchase approval & receipts)
- MAGASINIER (Stock & Receipts, blocked from purchase approval & payments)
- COMPTABLE (Invoicing & Payments, blocked from purchase approval & receipts)
"""

import sys
from datetime import datetime, timezone
sys.path.insert(0, "apps/backend")

from fastapi.testclient import TestClient
from app.main import app
from app.db.database import SessionLocal
from app.models.user_model import User
from app.models.partner_model import BusinessPartner, PartnerType
from app.models.product_model import Product
from app.models.stock_model import Warehouse
from app.models.purchase_model import PurchaseOrder, PurchaseOrderStatus, PurchaseOrderItem
from app.models.invoice_model import Invoice, InvoiceStatus
from app.security.jwt import create_access_token

def run_rbac_tests():
    db = SessionLocal()
    client = TestClient(app)

    print("=" * 80)
    print("PESAGE ERP — RBAC & PERMISSIONS SECURITY AUDIT SUITE")
    print("=" * 80)

    # 1. Fetch Users
    user_admin = db.query(User).filter(User.email == "admin@example.com").first()
    user_commercial = db.query(User).filter(User.email == "karim.bennani@pesage2000.ma").first()
    user_comptable = db.query(User).filter(User.email == "sara@example.com").first()
    user_magasinier = db.query(User).filter(User.email == "yassine.alami@pesage2000.ma").first()

    assert user_admin, "Admin user not found"
    assert user_commercial, "Commercial user not found"
    assert user_comptable, "Comptable user not found"
    assert user_magasinier, "Magasinier user not found"

    # Generate Bearer tokens
    token_admin = create_access_token({"sub": str(user_admin.id), "email": user_admin.email})
    token_commercial = create_access_token({"sub": str(user_commercial.id), "email": user_commercial.email})
    token_comptable = create_access_token({"sub": str(user_comptable.id), "email": user_comptable.email})
    token_magasinier = create_access_token({"sub": str(user_magasinier.id), "email": user_magasinier.email})

    headers_admin = {"Authorization": f"Bearer {token_admin}"}
    headers_commercial = {"Authorization": f"Bearer {token_commercial}"}
    headers_comptable = {"Authorization": f"Bearer {token_comptable}"}
    headers_magasinier = {"Authorization": f"Bearer {token_magasinier}"}

    results = []

    # Prepare prerequisites in DB
    supplier = db.query(BusinessPartner).filter(BusinessPartner.partner_type.in_([PartnerType.SUPPLIER, PartnerType.CUSTOMER_SUPPLIER])).first()
    product = db.query(Product).first()
    warehouse = db.query(Warehouse).first()

    # Create a test Purchase Order in DRAFT
    ts = datetime.now().strftime("%H%M%S")
    po = PurchaseOrder(
        reference=f"PO-RBAC-{ts}",
        supplier_id=supplier.id,
        status=PurchaseOrderStatus.DRAFT,
        order_date=datetime.now(timezone.utc),
        subtotal_ht=1500.0,
        tax_amount=300.0,
        total_ttc=1800.0,
        created_by=user_admin.id,
    )
    db.add(po)
    db.flush()

    po_item = PurchaseOrderItem(
        purchase_order_id=po.id,
        product_id=product.id,
        quantity_ordered=5.0,
        unit_price_ht=300.0,
        tax_rate=20.0,
        discount_rate=0.0,
        line_subtotal_ht=1500.0,
        line_tax=300.0,
        line_total_ttc=1800.0,
        quantity_received=0.0,
        quantity_remaining=5.0,
    )
    db.add(po_item)
    db.commit()
    db.refresh(po)

    print(f"\n[SETUP] Test Purchase Order created: {po.reference} (ID: {po.id})")

    # =========================================================================
    # TEST 1: purchases.approve
    # Route: POST /api/v1/purchases/{po.id}/approve
    # =========================================================================
    print("\n--- TEST SUITE 1: Permission `purchases.approve` ---")

    # 1.1 Commercial tries to approve PO -> Expect 403
    r = client.post(f"/api/v1/purchases/{po.id}/approve", headers=headers_commercial)
    pass_comm = (r.status_code == 403)
    results.append(("purchases.approve", "COMMERCIAL", "POST /purchases/{id}/approve", 403, r.status_code, pass_comm))
    print(f"  [COMMERCIAL] Status: {r.status_code} (Expected 403) -> {'PASS' if pass_comm else 'FAIL'}")

    # 1.2 Magasinier tries to approve PO -> Expect 403
    r = client.post(f"/api/v1/purchases/{po.id}/approve", headers=headers_magasinier)
    pass_mag = (r.status_code == 403)
    results.append(("purchases.approve", "MAGASINIER", "POST /purchases/{id}/approve", 403, r.status_code, pass_mag))
    print(f"  [MAGASINIER] Status: {r.status_code} (Expected 403) -> {'PASS' if pass_mag else 'FAIL'}")

    # 1.3 Comptable tries to approve PO -> Expect 403
    r = client.post(f"/api/v1/purchases/{po.id}/approve", headers=headers_comptable)
    pass_comp = (r.status_code == 403)
    results.append(("purchases.approve", "COMPTABLE", "POST /purchases/{id}/approve", 403, r.status_code, pass_comp))
    print(f"  [COMPTABLE] Status: {r.status_code} (Expected 403) -> {'PASS' if pass_comp else 'FAIL'}")

    # 1.4 Admin approves PO -> Expect 200
    r = client.post(f"/api/v1/purchases/{po.id}/approve", headers=headers_admin)
    pass_admin = (r.status_code == 200)
    results.append(("purchases.approve", "ADMIN", "POST /purchases/{id}/approve", 200, r.status_code, pass_admin))
    print(f"  [ADMIN] Status: {r.status_code} (Expected 200) -> {'PASS' if pass_admin else 'FAIL'}")

    # Verify PO is now APPROVED
    db.refresh(po)
    assert po.status == PurchaseOrderStatus.APPROVED, f"PO status is {po.status}, expected APPROVED"

    # =========================================================================
    # TEST 2: purchase_receipts.create
    # Route: POST /api/v1/purchase-receipts
    # =========================================================================
    print("\n--- TEST SUITE 2: Permission `purchase_receipts.create` ---")

    receipt_payload = {
        "purchase_order_id": po.id,
        "warehouse_id": warehouse.id,
        "receipt_date": datetime.now(timezone.utc).isoformat(),
        "notes": "RBAC verification test receipt",
        "items": [
            {
                "purchase_order_item_id": po_item.id,
                "product_id": product.id,
                "warehouse_id": warehouse.id,
                "quantity_received": 2.0,
                "notes": "Partial receipt test",
            }
        ]
    }

    # 2.1 Commercial tries to create receipt -> Expect 403
    r = client.post("/api/v1/purchase-receipts", json=receipt_payload, headers=headers_commercial)
    pass_comm_rec = (r.status_code == 403)
    results.append(("purchase_receipts.create", "COMMERCIAL", "POST /purchase-receipts", 403, r.status_code, pass_comm_rec))
    print(f"  [COMMERCIAL] Status: {r.status_code} (Expected 403) -> {'PASS' if pass_comm_rec else 'FAIL'}")

    # 2.2 Comptable tries to create receipt -> Expect 403
    r = client.post("/api/v1/purchase-receipts", json=receipt_payload, headers=headers_comptable)
    pass_comp_rec = (r.status_code == 403)
    results.append(("purchase_receipts.create", "COMPTABLE", "POST /purchase-receipts", 403, r.status_code, pass_comp_rec))
    print(f"  [COMPTABLE] Status: {r.status_code} (Expected 403) -> {'PASS' if pass_comp_rec else 'FAIL'}")

    # 2.3 Magasinier creates receipt -> Expect 201
    r = client.post("/api/v1/purchase-receipts", json=receipt_payload, headers=headers_magasinier)
    pass_mag_rec = (r.status_code == 201)
    results.append(("purchase_receipts.create", "MAGASINIER", "POST /purchase-receipts", 201, r.status_code, pass_mag_rec))
    print(f"  [MAGASINIER] Status: {r.status_code} (Expected 201) -> {'PASS' if pass_mag_rec else 'FAIL'}")

    # =========================================================================
    # TEST 3: payments.create
    # Route: POST /api/v1/payments
    # =========================================================================
    print("\n--- TEST SUITE 3: Permission `payments.create` ---")

    # Find or use an existing issued invoice
    invoice = db.query(Invoice).filter(Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID])).first()
    if invoice:
        payment_payload = {
            "invoice_id": invoice.id,
            "amount": 5.0,
            "payment_method": "VIREMENT",
            "payment_date": datetime.now(timezone.utc).isoformat(),
            "transaction_reference": f"VIR-RBAC-{ts}",
            "notes": "RBAC verification payment",
        }

        # 3.1 Magasinier tries to create payment -> Expect 403
        r = client.post("/api/v1/payments", json=payment_payload, headers=headers_magasinier)
        pass_mag_pay = (r.status_code == 403)
        results.append(("payments.create", "MAGASINIER", "POST /payments", 403, r.status_code, pass_mag_pay))
        print(f"  [MAGASINIER] Status: {r.status_code} (Expected 403) -> {'PASS' if pass_mag_pay else 'FAIL'}")

        # 3.2 Commercial tries to create payment -> Expect 403
        r = client.post("/api/v1/payments", json=payment_payload, headers=headers_commercial)
        pass_comm_pay = (r.status_code == 403)
        results.append(("payments.create", "COMMERCIAL", "POST /payments", 403, r.status_code, pass_comm_pay))
        print(f"  [COMMERCIAL] Status: {r.status_code} (Expected 403) -> {'PASS' if pass_comm_pay else 'FAIL'}")

        # 3.3 Comptable creates payment -> Expect 201
        r = client.post("/api/v1/payments", json=payment_payload, headers=headers_comptable)
        pass_comp_pay = (r.status_code == 201)
        results.append(("payments.create", "COMPTABLE", "POST /payments", 201, r.status_code, pass_comp_pay))
        print(f"  [COMPTABLE] Status: {r.status_code} (Expected 201) -> {'PASS' if pass_comp_pay else 'FAIL'}")
    else:
        print("  [SKIP] No issued invoice available for payments.create test")

    # =========================================================================
    # SUMMARY TABLE
    # =========================================================================
    print("\n" + "=" * 80)
    print("RBAC & PERMISSIONS TEST RESULTS MATRIX")
    print("=" * 80)
    print(f"{'Permission':<26} | {'Role':<12} | {'Endpoint':<35} | {'Expected':<8} | {'Got':<5} | {'Verdict'}")
    print("-" * 100)
    all_passed = True
    for perm, role, endpoint, exp, got, verdict in results:
        status_str = "PASS" if verdict else "FAIL"
        if not verdict:
            all_passed = False
        print(f"{perm:<26} | {role:<12} | {endpoint:<35} | {exp:<8} | {got:<5} | {status_str}")

    print("=" * 100)
    print(f"OVERALL RBAC VERDICT: {'ALL TESTS PASSED (100% OK)' if all_passed else 'SOME TESTS FAILED'}")

    db.close()
    return all_passed

if __name__ == "__main__":
    success = run_rbac_tests()
    sys.exit(0 if success else 1)
