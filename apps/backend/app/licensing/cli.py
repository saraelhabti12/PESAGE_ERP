"""
Administrator CLI for the installation identity (R2 design §5.2). Run from apps/backend:

  python -m app.licensing.cli show-identity
  python -m app.licensing.cli resolve-identity --use db   --yes   # keep the database ID, rewrite the disk file
  python -m app.licensing.cli resolve-identity --use disk --yes   # keep the disk ID, rewrite the DB (clears the token)

Never run resolve-identity without understanding why the IDs differ (database clone,
volume re-attached to another server...). Keeping the wrong side can detach this
server from its license. Restart the backend afterwards.
"""
import argparse
import sys

from app.db.database import engine
from app.licensing.licensing_config import load_config
from app.licensing.pg_store import SqlLicenseStateStore
from app.licensing.sdk.pesage_license_client import InstallationIdentity
from app.licensing.sdk.pesage_license_client.errors import (
    IdentityConflictError,
    IdentityCorruptError,
    IdentityStorageError,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.licensing.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show-identity")
    resolve = sub.add_parser("resolve-identity")
    resolve.add_argument("--use", required=True, choices=["db", "disk"])
    resolve.add_argument("--yes", action="store_true", help="Confirm this administrator decision")
    args = parser.parse_args(argv)

    cfg = load_config()
    ident = InstallationIdentity(SqlLicenseStateStore(engine), cfg.installation_id_file)
    if args.cmd == "show-identity":
        values, problems = {}, []
        for name, reader in (("database", ident.read_db), ("disk", ident.read_disk)):
            try:
                values[name] = reader()
            except (IdentityCorruptError, IdentityStorageError) as exc:
                values[name] = None
                problems.append(f"{name}: {exc}")
        print(f"file:     {cfg.installation_id_file}")
        print(f"database: {values['database']}\ndisk:     {values['disk']}")
        if problems:
            print("status:   CORRUPT (" + "; ".join(problems) + ")")
        elif values["database"] and values["disk"] and values["database"] != values["disk"]:
            print("status:   CONFLICT")
        else:
            print("status:   consistent or incomplete")
        return 0

    if not args.yes:
        print("Refusing without --yes. Keeping the wrong side can detach this server from its license.", file=sys.stderr)
        return 2
    try:
        res = ident.resolve_conflict(args.use, confirm=True)
    except (ValueError, IdentityConflictError, IdentityCorruptError, IdentityStorageError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Resolved: installation_id={res.installation_id} ({res.action}). Restart the ERP backend.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
