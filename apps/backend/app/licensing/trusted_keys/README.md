# Pinned public keys of the PESAGE Licensing Authority

Put the authority's **public** verification key(s) here as `<kid>_public.pem` (or `<kid>.pem`).
Tokens signed by any other key are rejected (SDK `TrustedKeyRing`, design §12.1).

- Development: copy `<kid>_public.pem` produced by R2 `backend/scripts/generate_keypair.py` (e.g. `pesage-dev-2026-v2_public.pem`).
- Production: ship the production public key(s) with the ERP release. During a key rotation, ship BOTH keys.
- NEVER put a private key here. The SDK refuses to load any file containing `PRIVATE KEY`.
