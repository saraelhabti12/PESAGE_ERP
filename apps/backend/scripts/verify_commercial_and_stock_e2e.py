"""
Comprehensive End-to-End Verification Script:
- Cycle Commercial Ventes (Client -> Devis -> Commande -> Livraison -> Facture -> Règlement)
- Cycle Commercial Achats (Fournisseur -> Commande Achat -> Bon de Réception -> Facture -> Règlement)
- Module Stock (Ajustements, Transferts inter-dépôts, Réservations, Inventaires et gardes-fous)

Runs directly against the PostgreSQL runtime database without resetting or deleting existing data.
"""

import sys
from datetime import datetime, timezone, timedelta
from typing import List

# Setup path
sys.path.insert(0, "apps/backend")

from app.db.database import SessionLocal
from app.models.user_model import User
from app.models.partner_model import BusinessPartner, PartnerType
from app.models.product_model import Product
from app.models.stock_model import (
    Warehouse,
    WarehouseType,
    StockBalance,
    StockMovementType,
    StockReservationStatus,
    InventorySessionStatus,
)
from app.models.quote_model import QuoteStatus
from app.models.sale_model import SaleStatus
from app.models.delivery_note_model import DeliveryNoteStatus
from app.models.purchase_model import PurchaseOrderStatus, PurchaseReceiptStatus
from app.models.invoice_model import InvoiceType, InvoiceStatus

from app.schemas.partner_schemas import PartnerCreate
from app.schemas.quote_schemas import QuoteCreate, QuoteItemCreate
from app.schemas.delivery_note_schemas import DeliveryNoteCreate, DeliveryNoteItemCreate
from app.schemas.purchase_schemas import (
    PurchaseOrderCreate,
    PurchaseOrderItemCreate,
    PurchaseReceiptCreate,
    PurchaseReceiptItemCreate,
)
from app.schemas.invoice_schemas import (
    InvoiceFromSaleCreate,
    InvoiceFromPurchaseCreate,
)
from app.schemas.payment_schemas import PaymentCreate

from app.services.partner_services import PartnerService
from app.services.quote_services import QuoteService
from app.services.sale_services import SaleService
from app.services.delivery_note_services import DeliveryNoteService
from app.services.purchase_services import PurchaseService, PurchaseReceiptService
from app.services.invoice_services import InvoiceService
from app.services.payment_services import PaymentService
from app.services.stock_services import StockService, InventoryService

from fastapi import HTTPException


def run_e2e_verification():
    db = SessionLocal()
    print("=" * 80)
    print("AUDIT & VÉRIFICATION DU CYCLE COMMERCIAL ET DU STOCK — PESAGE ERP")
    print("=" * 80)

    try:
        # Get admin user
        admin = db.query(User).filter(User.email == "admin@pesage.ma").first()
        if not admin:
            admin = db.query(User).first()
        user_id = admin.id
        print(f"Utilisateur de test : {admin.first_name} {admin.last_name} (ID: {user_id})")

        # Fetch warehouses
        warehouses = db.query(Warehouse).filter(Warehouse.is_active == True).all()
        if len(warehouses) < 2:
            wh_a = Warehouse(code="DEP-TEST-A", name="Dépôt Principal Test", type=WarehouseType.PRINCIPAL, is_active=True)
            wh_b = Warehouse(code="DEP-TEST-B", name="Dépôt Secondaire Test", type=WarehouseType.SECONDAIRE, is_active=True)
            db.add_all([wh_a, wh_b])
            db.commit()
            warehouses = [wh_a, wh_b]
        wh_main, wh_dest = warehouses[0], warehouses[1]
        print(f"Dépôts utilisés : Dépôt 1 = '{wh_main.name}' (ID: {wh_main.id}), Dépôt 2 = '{wh_dest.name}' (ID: {wh_dest.id})")

        # Fetch or ensure stock-tracked products
        products = db.query(Product).filter(Product.is_active == True, Product.track_stock == True).limit(2).all()
        if len(products) < 2:
            raise RuntimeError("Moins de 2 produits suivis en stock trouvés dans la base.")
        prod1, prod2 = products[0], products[1]
        print(f"Produits de test : '{prod1.designation}' (ID: {prod1.id}), '{prod2.designation}' (ID: {prod2.id})")

        # =========================================================================
        # SECTION 1 : CYCLE COMMERCIAL VENTES
        # Client -> Devis -> Commande -> Bon de livraison -> Facture -> Règlement
        # =========================================================================
        print("\n" + "-" * 60)
        print("SECTION 1 : VÉRIFICATION CYCLE VENTES (CLIENT -> PAIEMENT)")
        print("-" * 60)

        # 1.1 Client
        client_code = f"CLI-E2E-{datetime.now().strftime('%H%M%S')}"
        partner_in = PartnerCreate(
            code=client_code,
            legal_name="STE AGRO EXPORT CASABLANCA SARL",
            trade_name="AgroExport Maroc",
            partner_type=PartnerType.CUSTOMER,
            ice="002938475000045",
            tax_id="40293845",
            registration_number="189283",
            phone="+212 522 99 88 77",
            email="contact@agroexport-maroc.ma",
            address="Zone Industrielle Ain Sebaa, Lot 14",
            city="Casablanca",
            country="Maroc",
            payment_terms="30 jours",
            is_active=True,
        )
        client = PartnerService.create_partner(db, partner_in)
        print(f"✓ 1.1 Client créé : {client.legal_name} (Code: {client.code}, ID: {client.id})")

        # 1.2 Devis
        q_item1 = QuoteItemCreate(
            product_id=prod1.id,
            quantity=10.0,
            unit_price_ht=1500.00,
            tax_rate=20.0,
            discount_rate=5.0, # 5% remobilisé
        )
        q_item2 = QuoteItemCreate(
            product_id=prod2.id,
            quantity=5.0,
            unit_price_ht=3200.00,
            tax_rate=20.0,
            discount_rate=0.0,
        )
        quote_in = QuoteCreate(
            customer_id=client.id,
            valid_until=datetime.now(timezone.utc) + timedelta(days=30),
            payment_terms="30 jours",
            payment_method="Virement bancaire",
            notes="Devis commercial de test pour démonstration client",
            items=[q_item1, q_item2],
        )
        quote = QuoteService.create_quote(db, quote_in, user_id=user_id)
        
        # Verify HT/TVA/TTC calculation
        expected_ht1 = round(10.0 * 1500.00 * 0.95, 2) # 14250.00
        expected_tax1 = round(expected_ht1 * 0.20, 2) # 2850.00
        expected_ttc1 = round(expected_ht1 + expected_tax1, 2) # 17100.00
        
        expected_ht2 = round(5.0 * 3200.00, 2) # 16000.00
        expected_tax2 = round(expected_ht2 * 0.20, 2) # 3200.00
        expected_ttc2 = round(expected_ht2 + expected_tax2, 2) # 19200.00

        expected_total_ht = expected_ht1 + expected_ht2 # 30250.00
        expected_total_tax = expected_tax1 + expected_tax2 # 6050.00
        expected_total_ttc = expected_ttc1 + expected_ttc2 # 36300.00

        assert abs(float(quote.subtotal_ht) - expected_total_ht) < 0.01, f"Erreur HT Devis: {quote.subtotal_ht} vs {expected_total_ht}"
        assert abs(float(quote.tax_amount) - expected_total_tax) < 0.01, f"Erreur TVA Devis: {quote.tax_amount} vs {expected_total_tax}"
        assert abs(float(quote.total_ttc) - expected_total_ttc) < 0.01, f"Erreur TTC Devis: {quote.total_ttc} vs {expected_total_ttc}"
        print(f"✓ 1.2 Devis créé : {quote.reference} | Total HT: {quote.subtotal_ht} DH, TVA: {quote.tax_amount} DH, TTC: {quote.total_ttc} DH (Calculs validés)")

        # 1.3 Acceptation Devis
        quote = QuoteService.accept_quote(db, quote.id)
        assert quote.status == QuoteStatus.ACCEPTED, "Le devis n'a pas basculé au statut ACCEPTED"
        print(f"✓ 1.3 Devis accepté avec succès : Statut = {quote.status.value}")

        # 1.4 Conversion Devis -> Vente (Commande client)
        sale = QuoteService.convert_to_sale(db, quote.id, user_id=user_id)
        assert sale.status == SaleStatus.DRAFT, "La vente issue du devis doit débuter au statut DRAFT"
        assert sale.customer_id == client.id, "Client mismatch"
        assert len(sale.items) == 2, "Items count mismatch"
        print(f"✓ 1.4 Conversion en Vente réussie : {sale.reference} | Statut initial = {sale.status.value}")

        # Ensure stock is sufficient for confirmation
        for s_item in sale.items:
            s_item.warehouse_id = wh_main.id
            bal = StockService.get_or_create_balance(db, s_item.product_id, wh_main.id)
            if float(bal.available_quantity) < float(s_item.quantity):
                needed = float(s_item.quantity) - float(bal.available_quantity) + 20.0
                StockService.add_stock(
                    db=db,
                    product_id=s_item.product_id,
                    warehouse_id=wh_main.id,
                    quantity=needed,
                    movement_type=StockMovementType.ADJUSTMENT_IN,
                    reason="Approvisionnement initial test E2E",
                    user_id=user_id,
                )
        db.commit()

        # 1.5 Confirmation Commande (Vérifie et déduit le stock source)
        initial_stock_p1 = float(StockService.get_or_create_balance(db, prod1.id, wh_main.id).quantity)
        sale = SaleService.confirm_sale(db, sale.id, user_id=user_id)
        after_stock_p1 = float(StockService.get_or_create_balance(db, prod1.id, wh_main.id).quantity)
        assert sale.status == SaleStatus.CONFIRMED, "La vente doit être au statut CONFIRMED"
        assert abs(initial_stock_p1 - after_stock_p1 - 10.0) < 0.01, "Le stock physique n'a pas été déduit correctement lors de la confirmation"
        print(f"✓ 1.5 Vente confirmée : {sale.reference} | Stock déduit ({initial_stock_p1} -> {after_stock_p1}) | Statut = {sale.status.value}")

        # 1.6 Livraison Partielle (50% des quantités)
        dn1_in = DeliveryNoteCreate(
            sale_id=sale.id,
            customer_id=client.id,
            delivery_date=datetime.now(timezone.utc),
            items=[
                DeliveryNoteItemCreate(sale_item_id=sale.items[0].id, delivered_quantity=5.0, warehouse_id=wh_main.id),
                DeliveryNoteItemCreate(sale_item_id=sale.items[1].id, delivered_quantity=2.0, warehouse_id=wh_main.id),
            ],
            notes="Première livraison partielle (50%)",
        )
        dn1 = DeliveryNoteService.create_delivery_note(db, dn1_in, user_id=user_id)
        db.refresh(sale)
        assert sale.status == SaleStatus.PARTIALLY_DELIVERED, f"Statut vente après livraison partielle: {sale.status.value}"
        print(f"✓ 1.6 Bon de livraison partiel créé : {dn1.reference} | Vente statut = {sale.status.value}")

        # 1.7 Tentative de sur-livraison (doit échouer)
        try:
            dn_excess = DeliveryNoteCreate(
                sale_id=sale.id,
                customer_id=client.id,
                delivery_date=datetime.now(timezone.utc),
                items=[
                    DeliveryNoteItemCreate(sale_item_id=sale.items[0].id, delivered_quantity=10.0, warehouse_id=wh_main.id),
                ],
            )
            DeliveryNoteService.create_delivery_note(db, dn_excess, user_id=user_id)
            assert False, "La tentative de sur-livraison aurait dû lever une HTTPException 400"
        except HTTPException as e:
            assert e.status_code == 400
            print(f"✓ 1.7 Garde-fou sur-livraison actif : Rejeté avec code {e.status_code} ({e.detail})")

        # 1.8 Livraison du Solde (reste 5.0 sur item 1 et 3.0 sur item 2)
        dn2_in = DeliveryNoteCreate(
            sale_id=sale.id,
            customer_id=client.id,
            delivery_date=datetime.now(timezone.utc),
            items=[
                DeliveryNoteItemCreate(sale_item_id=sale.items[0].id, delivered_quantity=5.0, warehouse_id=wh_main.id),
                DeliveryNoteItemCreate(sale_item_id=sale.items[1].id, delivered_quantity=3.0, warehouse_id=wh_main.id),
            ],
            notes="Livraison finale solde",
        )
        dn2 = DeliveryNoteService.create_delivery_note(db, dn2_in, user_id=user_id)
        db.refresh(sale)
        assert sale.status == SaleStatus.DELIVERED, f"Statut vente après livraison totale: {sale.status.value}"
        print(f"✓ 1.8 Bon de livraison finale créé : {dn2.reference} | Vente statut = {sale.status.value} (100% Livré)")

        # 1.9 Génération Facture Client
        inv_in = InvoiceFromSaleCreate(
            sale_id=sale.id,
            invoice_date=datetime.now(timezone.utc),
            payment_terms="30 jours",
            notes="Facture émise suite à livraison complète",
        )
        invoice = InvoiceService.create_invoice_from_sale(db, inv_in, user_id=user_id)
        assert invoice.invoice_type == InvoiceType.CUSTOMER, "Type facture incorrect"
        assert invoice.status == InvoiceStatus.ISSUED, "Statut facture incorrect"
        assert abs(float(invoice.total_ttc) - expected_total_ttc) < 0.01, f"TTC Facture mismatch: {invoice.total_ttc} vs {expected_total_ttc}"
        assert abs(float(invoice.amount_due) - expected_total_ttc) < 0.01, "amount_due initial mismatch"
        assert abs(float(invoice.amount_paid) - 0.0) < 0.01, "amount_paid initial mismatch"
        print(f"✓ 1.9 Facture client générée : {invoice.reference} | Total TTC: {invoice.total_ttc} DH | Reste dû: {invoice.amount_due} DH | Statut = {invoice.status.value}")

        # 1.10 Règlement Partiel (Ex: 20 000 DH)
        pay1_in = PaymentCreate(
            invoice_id=invoice.id,
            amount=20000.00,
            payment_date=datetime.now(timezone.utc),
            payment_method="Virement bancaire",
            transaction_reference="VIR-CLI-001",
            notes="Acompte partiel client",
        )
        pay1 = PaymentService.create_payment(db, pay1_in, user_id=user_id)
        db.refresh(invoice)
        expected_due_1 = round(expected_total_ttc - 20000.00, 2)
        assert invoice.status == InvoiceStatus.PARTIALLY_PAID, f"Statut facture après acompte: {invoice.status.value}"
        assert abs(float(invoice.amount_due) - expected_due_1) < 0.01, f"Reste dû mismatch: {invoice.amount_due} vs {expected_due_1}"
        print(f"✓ 1.10 Règlement partiel enregistré : {pay1.reference} (20 000 DH) | Reste dû = {invoice.amount_due} DH | Facture statut = {invoice.status.value}")

        # 1.11 Tentative de sur-paiement (doit échouer)
        try:
            pay_excess = PaymentCreate(
                invoice_id=invoice.id,
                amount=expected_due_1 + 5000.00,
                payment_date=datetime.now(timezone.utc),
                payment_method="Virement bancaire",
            )
            PaymentService.create_payment(db, pay_excess, user_id=user_id)
            assert False, "La tentative de sur-paiement aurait dû lever une HTTPException 400"
        except HTTPException as e:
            assert e.status_code == 400
            print(f"✓ 1.11 Garde-fou sur-paiement actif : Rejeté avec code {e.status_code} ({e.detail})")

        # 1.12 Règlement du Solde
        pay2_in = PaymentCreate(
            invoice_id=invoice.id,
            amount=expected_due_1,
            payment_date=datetime.now(timezone.utc),
            payment_method="Virement bancaire",
            transaction_reference="VIR-CLI-002",
            notes="Paiement solde final",
        )
        pay2 = PaymentService.create_payment(db, pay2_in, user_id=user_id)
        db.refresh(invoice)
        assert invoice.status == InvoiceStatus.PAID, f"Statut facture après solde: {invoice.status.value}"
        assert abs(float(invoice.amount_due) - 0.0) < 0.01, f"Reste dû non nul: {invoice.amount_due}"
        assert abs(float(invoice.amount_paid) - expected_total_ttc) < 0.01, f"Total payé mismatch: {invoice.amount_paid}"
        print(f"✓ 1.12 Règlement final solde enregistré : {pay2.reference} ({expected_due_1} DH) | Facture statut = {invoice.status.value} (100% Payée)")

        # =========================================================================
        # SECTION 2 : CYCLE COMMERCIAL ACHATS
        # Fournisseur -> Commande Achat -> Bon de Réception -> Facture -> Règlement
        # =========================================================================
        print("\n" + "-" * 60)
        print("SECTION 2 : VÉRIFICATION CYCLE ACHATS (FOURNISSEUR -> PAIEMENT)")
        print("-" * 60)

        # 2.1 Fournisseur
        supp_code = f"FOURN-E2E-{datetime.now().strftime('%H%M%S')}"
        supp_in = PartnerCreate(
            code=supp_code,
            legal_name="METTLER TOLEDO MAROC SA",
            trade_name="Mettler Toledo",
            partner_type=PartnerType.SUPPLIER,
            ice="001827364000088",
            tax_id="30182736",
            registration_number="124578",
            phone="+212 522 33 44 55",
            email="commandes@mettler-toledo.ma",
            address="Bd Abdelmoumen, Résidence Les Fleurs",
            city="Casablanca",
            country="Maroc",
            payment_terms="45 jours",
            is_active=True,
        )
        supplier = PartnerService.create_partner(db, supp_in)
        print(f"✓ 2.1 Fournisseur créé : {supplier.legal_name} (Code: {supplier.code}, ID: {supplier.id})")

        # 2.2 Commande d'Achat Fournisseur
        po_item1 = PurchaseOrderItemCreate(
            product_id=prod1.id,
            quantity_ordered=20.0,
            unit_price_ht=1100.00,
            tax_rate=20.0,
            discount_rate=0.0,
        )
        po_item2 = PurchaseOrderItemCreate(
            product_id=prod2.id,
            quantity_ordered=10.0,
            unit_price_ht=2400.00,
            tax_rate=20.0,
            discount_rate=0.0,
        )
        po_in = PurchaseOrderCreate(
            supplier_id=supplier.id,
            payment_terms="45 jours",
            payment_method="Virement bancaire",
            notes="Bon de commande achat de test démonstration",
            items=[po_item1, po_item2],
        )
        po = PurchaseService.create_purchase_order(db, po_in, user_id=user_id)
        
        expected_po_ht = round(20.0 * 1100.00 + 10.0 * 2400.00, 2) # 22000 + 24000 = 46000.00
        expected_po_tax = round(expected_po_ht * 0.20, 2) # 9200.00
        expected_po_ttc = round(expected_po_ht + expected_po_tax, 2) # 55200.00

        assert abs(float(po.subtotal_ht) - expected_po_ht) < 0.01
        assert abs(float(po.tax_amount) - expected_po_tax) < 0.01
        assert abs(float(po.total_ttc) - expected_po_ttc) < 0.01
        print(f"✓ 2.2 Commande d'achat créée : {po.reference} | Total HT: {po.subtotal_ht} DH, TTC: {po.total_ttc} DH | Statut initial = {po.status.value}")

        # 2.3 Garde-fou d'approbation préalable : tentative de réceptionner une commande DRAFT (doit être refusée)
        try:
            early_rec_in = PurchaseReceiptCreate(
                purchase_order_id=po.id,
                warehouse_id=wh_main.id,
                receipt_date=datetime.now(timezone.utc),
                items=[
                    PurchaseReceiptItemCreate(
                        purchase_order_item_id=po.items[0].id,
                        product_id=prod1.id,
                        quantity_received=5.0,
                        warehouse_id=wh_main.id,
                    )
                ],
            )
            PurchaseReceiptService.create_receipt(db, early_rec_in, user_id=user_id)
            assert False, "La réception d'une commande non approuvée aurait dû être rejetée"
        except HTTPException as e:
            assert e.status_code == 400
            print(f"✓ 2.3 Garde-fou d'approbation préalable actif : Rejet de réception sur commande DRAFT ({e.detail})")

        # 2.4 Approbation formelle de la commande par un responsable habilité
        po = PurchaseService.approve_purchase_order(db, po.id, user_id=user_id)
        assert po.status == PurchaseOrderStatus.APPROVED
        print(f"✓ 2.4 Commande d'achat approuvée avec succès : Statut = {po.status.value}")

        # 2.5 Vérification de la disponibilité immédiate dans la liste RECEIVABLE
        rec_orders, rec_total = PurchaseService.list_purchase_orders(db, status_filter="RECEIVABLE", supplier_id=supplier.id)
        po_ids_found = [o.id for o in rec_orders]
        assert po.id in po_ids_found, f"Le bon de commande approuvé {po.reference} doit figurer dans RECEIVABLE"
        print(f"✓ 2.5 Commande approuvée bien présente dans la liste des commandes à réceptionner (RECEIVABLE)")

        # 2.6 Réception Partielle (50% : 10 sur prod1, 5 sur prod2)
        stock_before_rec = float(StockService.get_or_create_balance(db, prod1.id, wh_main.id).quantity)
        rec1_in = PurchaseReceiptCreate(
            purchase_order_id=po.id,
            warehouse_id=wh_main.id,
            receipt_date=datetime.now(timezone.utc),
            items=[
                PurchaseReceiptItemCreate(
                    purchase_order_item_id=po.items[0].id,
                    product_id=prod1.id,
                    quantity_received=10.0,
                    warehouse_id=wh_main.id,
                ),
                PurchaseReceiptItemCreate(
                    purchase_order_item_id=po.items[1].id,
                    product_id=prod2.id,
                    quantity_received=5.0,
                    warehouse_id=wh_main.id,
                ),
            ],
            notes="Première réception fournisseur partielle (50%)",
        )
        rec1 = PurchaseReceiptService.create_receipt(db, rec1_in, user_id=user_id)
        db.refresh(po)
        stock_after_rec = float(StockService.get_or_create_balance(db, prod1.id, wh_main.id).quantity)
        assert po.status == PurchaseOrderStatus.PARTIALLY_RECEIVED, f"Statut commande après réception partielle: {po.status.value}"
        assert abs(stock_after_rec - stock_before_rec - 10.0) < 0.01, f"Stock non incrémenté lors de la réception: {stock_before_rec} -> {stock_after_rec}"
        print(f"✓ 2.4 Réception partielle enregistrée : {rec1.reference} | Stock dépôt principal incrémenté (+10) | Commande statut = {po.status.value}")

        # 2.5 Tentative de sur-réception (doit échouer)
        try:
            rec_excess = PurchaseReceiptCreate(
                purchase_order_id=po.id,
                warehouse_id=wh_main.id,
                receipt_date=datetime.now(timezone.utc),
                items=[
                    PurchaseReceiptItemCreate(
                        purchase_order_item_id=po.items[0].id,
                        product_id=prod1.id,
                        quantity_received=25.0, # reste 10.0
                        warehouse_id=wh_main.id,
                    ),
                ],
            )
            PurchaseReceiptService.create_receipt(db, rec_excess, user_id=user_id)
            assert False, "La tentative de sur-réception aurait dû lever une HTTPException 400"
        except HTTPException as e:
            assert e.status_code == 400
            print(f"✓ 2.5 Garde-fou sur-réception actif : Rejeté avec code {e.status_code} ({e.detail})")

        # 2.6 Réception Finale du Solde (10 sur prod1, 5 sur prod2)
        rec2_in = PurchaseReceiptCreate(
            purchase_order_id=po.id,
            warehouse_id=wh_main.id,
            receipt_date=datetime.now(timezone.utc),
            items=[
                PurchaseReceiptItemCreate(
                    purchase_order_item_id=po.items[0].id,
                    product_id=prod1.id,
                    quantity_received=10.0,
                    warehouse_id=wh_main.id,
                ),
                PurchaseReceiptItemCreate(
                    purchase_order_item_id=po.items[1].id,
                    product_id=prod2.id,
                    quantity_received=5.0,
                    warehouse_id=wh_main.id,
                ),
            ],
            notes="Réception finale solde commande",
        )
        rec2 = PurchaseReceiptService.create_receipt(db, rec2_in, user_id=user_id)
        db.refresh(po)
        assert po.status == PurchaseOrderStatus.RECEIVED, f"Statut commande après réception solde: {po.status.value}"
        print(f"✓ 2.6 Réception finale enregistrée : {rec2.reference} | Commande statut = {po.status.value} (100% Reçue)")

        # 2.7 Facture Fournisseur générée depuis la commande d'achat
        supp_inv_in = InvoiceFromPurchaseCreate(
            purchase_order_id=po.id,
            invoice_date=datetime.now(timezone.utc),
            payment_terms="45 jours",
            notes="Facture reçue du fournisseur pour le bon de commande",
        )
        supp_inv = InvoiceService.create_invoice_from_purchase_order(db, supp_inv_in, user_id=user_id)
        assert supp_inv.invoice_type == InvoiceType.SUPPLIER, "Type facture incorrect"
        assert supp_inv.status == InvoiceStatus.ISSUED, "Statut facture incorrect"
        assert abs(float(supp_inv.total_ttc) - expected_po_ttc) < 0.01
        print(f"✓ 2.7 Facture fournisseur créée : {supp_inv.reference} | Total TTC: {supp_inv.total_ttc} DH | Statut = {supp_inv.status.value}")

        # 2.8 Règlement Fournisseur
        supp_pay_in = PaymentCreate(
            invoice_id=supp_inv.id,
            amount=expected_po_ttc,
            payment_date=datetime.now(timezone.utc),
            payment_method="Virement bancaire",
            transaction_reference="VIR-FOURN-001",
            notes="Règlement intégral de la facture fournisseur",
        )
        supp_pay = PaymentService.create_payment(db, supp_pay_in, user_id=user_id)
        db.refresh(supp_inv)
        assert supp_inv.status == InvoiceStatus.PAID, f"Statut facture fournisseur après règlement: {supp_inv.status.value}"
        assert abs(float(supp_inv.amount_due) - 0.0) < 0.01
        print(f"✓ 2.8 Règlement fournisseur enregistré : {supp_pay.reference} ({supp_pay.amount} DH) | Facture fournisseur statut = {supp_inv.status.value} (100% Payée)")

        # =========================================================================
        # SECTION 3 : GESTION DU STOCK, TRANSFERTS ET INVENTAIRES
        # =========================================================================
        print("\n" + "-" * 60)
        print("SECTION 3 : GESTION DU STOCK, TRANSFERTS INTER-DÉPÔTS ET INVENTAIRE")
        print("-" * 60)

        # 3.1 Vérification de la formule : disponible = total - réservé
        bal_p1 = StockService.get_or_create_balance(db, prod1.id, wh_main.id)
        assert abs(float(bal_p1.available_quantity) - (float(bal_p1.quantity) - float(bal_p1.reserved_quantity))) < 0.001
        print(f"✓ 3.1 Formule stock disponible vérifiée : Disponible ({bal_p1.available_quantity}) = Physique ({bal_p1.quantity}) - Réservé ({bal_p1.reserved_quantity})")

        # 3.2 Transfert inter-dépôts (Dépôt 1 -> Dépôt 2)
        qty_to_transfer = 5.0
        src_stock_before = float(StockService.get_or_create_balance(db, prod1.id, wh_main.id).quantity)
        dest_stock_before = float(StockService.get_or_create_balance(db, prod1.id, wh_dest.id).quantity)

        src_bal, dest_bal = StockService.transfer_stock(
            db=db,
            product_id=prod1.id,
            source_warehouse_id=wh_main.id,
            dest_warehouse_id=wh_dest.id,
            quantity=qty_to_transfer,
            reason="Rééquilibrage stock de test",
            user_id=user_id,
        )
        assert abs(float(src_bal.quantity) - (src_stock_before - qty_to_transfer)) < 0.01, "Déduction source transfert incorrecte"
        assert abs(float(dest_bal.quantity) - (dest_stock_before + qty_to_transfer)) < 0.01, "Ajout destination transfert incorrect"
        print(f"✓ 3.2 Transfert inter-dépôts réussi ({qty_to_transfer} unités) : {wh_main.name} ({src_stock_before} -> {src_bal.quantity}) -> {wh_dest.name} ({dest_stock_before} -> {dest_bal.quantity})")

        # 3.3 Garde-fou transfert : source == destination (doit échouer)
        try:
            StockService.transfer_stock(
                db=db,
                product_id=prod1.id,
                source_warehouse_id=wh_main.id,
                dest_warehouse_id=wh_main.id,
                quantity=1.0,
            )
            assert False, "Le transfert avec source == dest aurait dû échouer"
        except HTTPException as e:
            assert e.status_code == 400
            print(f"✓ 3.3 Garde-fou transfert source==dest actif : Rejeté avec code {e.status_code} ({e.detail})")

        # 3.4 Réservations de stock (reserve -> release, reserve -> consume)
        res1 = StockService.reserve_stock(
            db=db,
            product_id=prod1.id,
            warehouse_id=wh_main.id,
            quantity=3.0,
            reference_type="MANUAL_TEST",
            reference_id=999,
            user_id=user_id,
        )
        db.refresh(bal_p1)
        assert res1.status == StockReservationStatus.ACTIVE
        print(f"✓ 3.4.1 Réservation active créée (3.0 unités) : Stock disponible réduit à {bal_p1.available_quantity}")

        # Libération de réservation
        res1_rel = StockService.release_reservation(db, res1.id, user_id=user_id)
        db.refresh(bal_p1)
        assert res1_rel.status == StockReservationStatus.RELEASED
        print(f"✓ 3.4.2 Réservation libérée avec succès : Stock disponible restauré à {bal_p1.available_quantity}")

        # Réservation et consommation
        res2 = StockService.reserve_stock(
            db=db,
            product_id=prod1.id,
            warehouse_id=wh_main.id,
            quantity=2.0,
            reference_type="SALE_TEST",
            reference_id=888,
            user_id=user_id,
        )
        phys_before = float(bal_p1.quantity)
        res2_cons = StockService.consume_reservation(db, res2.id, user_id=user_id)
        db.refresh(bal_p1)
        assert res2_cons.status == StockReservationStatus.CONSUMED
        assert abs(float(bal_p1.quantity) - (phys_before - 2.0)) < 0.01
        print(f"✓ 3.4.3 Réservation consommée : Stock physique déduit ({phys_before} -> {bal_p1.quantity})")

        # 3.5 Cycle Complet d'Inventaire Physique
        # Session d'inventaire sur wh_dest
        inv_session = InventoryService.create_session(
            db=db,
            warehouse_id=wh_dest.id,
            notes="Session d'inventaire de contrôle de test",
            user_id=user_id,
        )
        assert inv_session.status == InventorySessionStatus.DRAFT
        print(f"✓ 3.5.1 Session d'inventaire créée : {inv_session.reference} (Dépôt: {wh_dest.name}, Statut: {inv_session.status.value})")

        # Démarrage
        inv_session = InventoryService.start_session(db, inv_session.id, user_id=user_id)
        assert inv_session.status == InventorySessionStatus.IN_PROGRESS
        print(f"✓ 3.5.2 Session démarrée : Statut = {inv_session.status.value}")

        # Comptage avec écart
        theo_qty = float(StockService.get_or_create_balance(db, prod1.id, wh_dest.id).quantity)
        counted_qty = theo_qty + 3.0 # Écart positif de +3 unités constatées physiquement
        item_count = InventoryService.update_item_count(
            db=db,
            session_id=inv_session.id,
            product_id=prod1.id,
            counted_quantity=counted_qty,
            reason="Surplus physique constaté au comptage",
        )
        assert abs(float(item_count.difference) - 3.0) < 0.01
        print(f"✓ 3.5.3 Comptage saisi : Théorique = {theo_qty}, Compté = {counted_qty}, Écart = +{item_count.difference}")

        # Validation de l'inventaire
        inv_session = InventoryService.validate_session(db, inv_session.id, user_id=user_id)
        assert inv_session.status == InventorySessionStatus.COMPLETED
        new_dest_bal = float(StockService.get_or_create_balance(db, prod1.id, wh_dest.id).quantity)
        assert abs(new_dest_bal - counted_qty) < 0.01, f"Le stock après inventaire ({new_dest_bal}) ne correspond pas au compté ({counted_qty})"
        print(f"✓ 3.5.4 Inventaire validé : Statut = {inv_session.status.value} | Stock régularisé avec succès à {new_dest_bal}")

        # 3.6 Garde-fou mouvements négatifs ou non autorisés
        try:
            StockService.remove_stock(
                db=db,
                product_id=prod1.id,
                warehouse_id=wh_dest.id,
                quantity=new_dest_bal + 1000.0, # Quantité impossible
                movement_type=StockMovementType.ADJUSTMENT_OUT,
                reason="Tentative sortie impossible",
            )
            assert False, "La sortie de stock excédentaire aurait dû échouer"
        except HTTPException as e:
            assert e.status_code == 400
            print(f"✓ 3.6 Garde-fou stock négatif actif : Rejeté avec code {e.status_code} ({e.detail})")

        print("\n" + "=" * 80)
        print("TOUS LES WORKFLOWS COMMERCIAUX, ACHATS ET STOCKS ONT ÉTÉ VÉRIFIÉS AVEC SUCCÈS !")
        print("=" * 80)

    finally:
        db.close()


if __name__ == "__main__":
    run_e2e_verification()
