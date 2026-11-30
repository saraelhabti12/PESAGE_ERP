"""
Safe cleanup script for E2E verification test data.
DEFAULT: Dry-run mode (read-only inspection).
To execute actual deletion: pass --confirm
"""

import sys
import argparse

sys.path.insert(0, "apps/backend")
from app.db.database import SessionLocal
from app.models.partner_model import BusinessPartner
from app.models.quote_model import Quote
from app.models.sale_model import Sale
from app.models.delivery_note_model import DeliveryNote
from app.models.invoice_model import Invoice
from app.models.payment_model import Payment
from app.models.purchase_model import PurchaseOrder, PurchaseReceipt
from app.models.stock_model import InventorySession, StockMovement, StockReservation


def inspect_and_cleanup(confirm: bool = False):
    db = SessionLocal()
    try:
        print("=" * 80)
        print("IDENTIFICATION DES DONNÉES DE TEST E2E DU CYCLE COMMERCIAL & STOCK")
        print("=" * 80)

        # 1. Test Partners
        clients = db.query(BusinessPartner).filter(BusinessPartner.code.like("CLI-E2E-%")).all()
        suppliers = db.query(BusinessPartner).filter(BusinessPartner.code.like("FOURN-E2E-%")).all()
        client_ids = [c.id for c in clients]
        supplier_ids = [s.id for s in suppliers]

        # 2. Sales Chain
        quotes = db.query(Quote).filter(Quote.customer_id.in_(client_ids)).all() if client_ids else []
        sales = db.query(Sale).filter(Sale.customer_id.in_(client_ids)).all() if client_ids else []
        sale_ids = [s.id for s in sales]
        dns = db.query(DeliveryNote).filter(DeliveryNote.customer_id.in_(client_ids)).all() if client_ids else []
        cust_invs = db.query(Invoice).filter(Invoice.customer_id.in_(client_ids)).all() if client_ids else []
        cust_inv_ids = [i.id for i in cust_invs]
        cust_pays = db.query(Payment).filter(Payment.invoice_id.in_(cust_inv_ids)).all() if cust_inv_ids else []

        # 3. Purchases Chain
        pos = db.query(PurchaseOrder).filter(PurchaseOrder.supplier_id.in_(supplier_ids)).all() if supplier_ids else []
        po_ids = [p.id for p in pos]
        recs = db.query(PurchaseReceipt).filter(PurchaseReceipt.purchase_order_id.in_(po_ids)).all() if po_ids else []
        supp_invs = db.query(Invoice).filter(Invoice.purchase_order_id.in_(po_ids)).all() if po_ids else []
        supp_inv_ids = [i.id for i in supp_invs]
        supp_pays = db.query(Payment).filter(Payment.invoice_id.in_(supp_inv_ids)).all() if supp_inv_ids else []

        # 4. Stock & Inventory
        inv_sess = db.query(InventorySession).filter(InventorySession.notes.like("%test%")).all()
        res_test = db.query(StockReservation).filter(StockReservation.reference_type.in_(["MANUAL_TEST", "SALE_TEST"])).all()

        print(f"• Clients de test ({len(clients)}) : {[c.code for c in clients]}")
        print(f"• Fournisseurs de test ({len(suppliers)}) : {[s.code for s in suppliers]}")
        print(f"• Devis de test ({len(quotes)}) : {[q.reference for q in quotes]}")
        print(f"• Ventes de test ({len(sales)}) : {[s.reference for s in sales]}")
        print(f"• Bons de livraison ({len(dns)}) : {[d.reference for d in dns]}")
        print(f"• Factures clients ({len(cust_invs)}) : {[i.reference for i in cust_invs]}")
        print(f"• Règlements clients ({len(cust_pays)}) : {[p.reference for p in cust_pays]}")
        print(f"• Commandes d'achat ({len(pos)}) : {[p.reference for p in pos]}")
        print(f"• Bons de réception ({len(recs)}) : {[r.reference for r in recs]}")
        print(f"• Factures fournisseurs ({len(supp_invs)}) : {[i.reference for i in supp_invs]}")
        print(f"• Règlements fournisseurs ({len(supp_pays)}) : {[p.reference for p in supp_pays]}")
        print(f"• Sessions d'inventaire ({len(inv_sess)}) : {[s.reference for s in inv_sess]}")
        print(f"• Réservations de stock ({len(res_test)}) : {[r.id for r in res_test]}")

        if not confirm:
            print("\nMODE LECTURE SEULE (DRY-RUN) : Aucune modification effectuée.")
            print("Pour exécuter la suppression après validation client, relancer avec :")
            print("  python apps/backend/scripts/cleanup_e2e_test_data.py --confirm")
            return

        # Transactional cleanup (in reverse dependency order)
        print("\nEXÉCUTION DU NETTOYAGE TRANSACTIONNEL...")
        
        for p in cust_pays + supp_pays:
            db.delete(p)
        db.flush()

        for inv in cust_invs + supp_invs:
            db.delete(inv)
        db.flush()

        for dn in dns:
            db.delete(dn)
        db.flush()

        for s in sales:
            db.delete(s)
        db.flush()

        for q in quotes:
            db.delete(q)
        db.flush()

        for r in recs:
            db.delete(r)
        db.flush()

        for po in pos:
            db.delete(po)
        db.flush()

        for sess in inv_sess:
            db.delete(sess)
        db.flush()

        for res in res_test:
            db.delete(res)
        db.flush()

        for part in clients + suppliers:
            db.delete(part)
        db.flush()

        db.commit()
        print("✓ Nettoyage sécurisé terminé avec succès ! Les données de démonstration d'origine sont intactes.")

    except Exception as e:
        db.rollback()
        print(f"ERREUR lors du nettoyage : {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", action="store_true", help="Confirmer la suppression réelle des données de test.")
    args = parser.parse_args()
    inspect_and_cleanup(confirm=args.confirm)

