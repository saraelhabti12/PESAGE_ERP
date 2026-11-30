import sys
sys.path.insert(0, 'apps/backend')
from app.db.database import SessionLocal
from app.models.user_model import User
from app.models.role_model import Role
from app.models.permission_model import Permission

db = SessionLocal()
users = db.query(User).all()
print(f'Total users: {len(users)}')
for u in users:
    roles = [r.name for r in u.roles]
    print(f'User ID {u.id}: {u.email} ({u.first_name} {u.last_name}) | Active: {u.is_active} | Roles: {roles}')

print('\nExisting Roles in DB:')
for r in db.query(Role).all():
    perms = [p.code for p in r.permissions]
    has_approve = "purchases.approve" in perms
    has_receipt = "purchase_receipts.create" in perms
    print(f'Role {r.name}: {len(perms)} perms | purchases.approve={has_approve} | purchase_receipts.create={has_receipt}')

db.close()
