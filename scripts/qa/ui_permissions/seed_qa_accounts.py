"""QA seed for the UI permission E2E check.

Creates 3 accounts through the real admin API (comptable, limited, noperm) plus sample
planning events and notifications.  SAFETY: refuses to run unless DATABASE_URL points to a
test database and ALLOW_QA_SEED=1 is set.

Run from apps/backend:   ALLOW_QA_SEED=1 DATABASE_URL=postgresql://.../erp_test_db python ../../scripts/qa/ui_permissions/seed_qa_accounts.py
"""
import os as _os
if _os.environ.get("ALLOW_QA_SEED") != "1" or "test" not in _os.environ.get("DATABASE_URL", "").lower():
    raise SystemExit("Refusing to seed: set ALLOW_QA_SEED=1 and use a *test* DATABASE_URL.")
import os, sys, uuid
sys.path.insert(0, os.getcwd())
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.db.database import SessionLocal
from app.models.notification_model import Notification
from app.models.planning_model import PlanningEvent, PlanningCategory
from app.models.user_model import User
from app.core.config import settings

ACCOUNTS = {
    "comptable": ("Karim", "Benali", ["products.view", "customers.view", "quotes.view", "sales.view",
                                      "delivery_notes.view", "invoices.view", "payments.view"]),
    "limited": ("Sara", "Magasin", ["stock.view", "warehouses.view", "planning.view"]),
    "noperm": ("Nadia", "Idrissi", []),
}
with TestClient(app) as c:
    a = c.post("/api/v1/auth/login", json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD}).json()
    H = {"Authorization": f"Bearer {a['access_token']}"}
    perms = {p["code"]: p["id"] for p in c.get("/api/v1/permissions", headers=H).json()}
    ids = {}
    for key, (fn, ln, codes) in ACCOUNTS.items():
        role_ids = []
        if codes:
            r = c.post("/api/v1/roles", json={"name": f"E2E_{key.upper()}", "permission_ids": [perms[x] for x in codes]}, headers=H)
            role_ids = [r.json()["id"]]
        u = c.post("/api/v1/users", json={"email": f"{key}@pesage2000.ma", "password": "Password123!", "first_name": fn,
                                          "last_name": ln, "role_ids": role_ids}, headers=H)
        assert u.status_code in (200, 201), u.text
        ids[key] = u.json()["id"]
    # some real catalogue data
    c.post("/api/v1/products", json={"name": "Balance commerciale 30kg", "sku": "BAL-30", "reference": "BAL-30"}, headers=H)

db = SessionLocal()
admin_id = db.query(User).filter(User.email == settings.ADMIN_EMAIL).first().id
now = datetime.now(timezone.utc)
def ev(t, cat, a=None, cb=None, d=0):
    db.add(PlanningEvent(title=t, category=cat, start_date=now + timedelta(days=d, hours=2), assigned_to_id=a, created_by_id=cb))
ev("Réunion de direction (admin)", PlanningCategory.ADMINISTRATIF, admin_id, admin_id, 0)
ev("Révision budget annuel (admin)", PlanningCategory.ADMINISTRATIF, admin_id, admin_id, 2)
ev("Intervention SAV pont-bascule", PlanningCategory.MAINTENANCE, None, admin_id, 1)
ev("Contrôle inventaire dépôt central", PlanningCategory.STOCK, ids["limited"], admin_id, 1)
ev("Vidange camion (flotte)", PlanningCategory.FLOTTE, ids["limited"], admin_id, 3)
for i in range(12):
    db.add(Notification(user_id=admin_id, title=f"Facture client émise FAC-2026-{100+i}", message="Une facture a été émise.", is_read=False,
                        created_at=now - timedelta(minutes=i)))
for i in range(3):
    db.add(Notification(user_id=ids["comptable"], title=f"Paiement enregistré REG-{i+1}", message="Règlement client enregistré.", is_read=False,
                        created_at=now - timedelta(minutes=i)))
db.commit(); db.close()
print("seeded", ids)
