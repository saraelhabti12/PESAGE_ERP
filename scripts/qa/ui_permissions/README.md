# UI permission QA (Playwright)

End-to-end check of the role-based dashboard, sidebar, URL guard, notifications, logo and favicon.

1. Start the stack on a **test** database (never production).
2. Seed the QA accounts (from `apps/backend`):
   `ALLOW_QA_SEED=1 DATABASE_URL=postgresql://erp_user:erp_password@localhost:5432/erp_test_db python ../../scripts/qa/ui_permissions/seed_qa_accounts.py`
   Accounts (password `Password123!`): `comptable@pesage2000.ma` (Produits + Gestion Commerciale),
   `limited@pesage2000.ma` (stock + planning), `noperm@pesage2000.ma` (no permission); plus the admin from `.env`.
3. `pip install playwright && playwright install chromium`
4. `QA_FRONTEND_URL=http://localhost:5173 QA_API_URL=http://localhost:8001 python e2e_ui_permissions.py run ./shots`
   → `shots/results.json` + screenshots (light/dark, collapsed sidebar, tablet).
