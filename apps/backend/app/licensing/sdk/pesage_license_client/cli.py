"""
Administrator CLI for the reference state store (template for the ERP's
`python -m erp.cli.licensing resolve-identity --use-db | --use-disk`).

  python -m pesage_license_client.cli show-identity    --db state.db --disk /app/data/installation.id
  python -m pesage_license_client.cli resolve-identity --db state.db --disk /app/data/installation.id --use db --yes
"""
import argparse
import sys
from pathlib import Path

from .errors import IdentityConflictError, IdentityCorruptError, IdentityStorageError
from .identity import InstallationIdentity
from .store import SqliteLicenseStateStore


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="pesage_license_client.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("show-identity", "resolve-identity"):
        sp = sub.add_parser(name)
        sp.add_argument("--db", required=True, type=Path)
        sp.add_argument("--disk", required=True, type=Path)
        if name == "resolve-identity":
            sp.add_argument("--use", required=True, choices=["db", "disk"])
            sp.add_argument("--yes", action="store_true", help="Confirm this irreversible administrator decision")
    args = p.parse_args(argv)
    ident = InstallationIdentity(SqliteLicenseStateStore(args.db), args.disk)
    if args.cmd == "show-identity":
        values, problems = {}, []
        for name, reader in (("database", ident.read_db), ("disk", ident.read_disk)):
            try:
                values[name] = reader()
            except (IdentityCorruptError, IdentityStorageError) as exc:
                values[name] = None
                problems.append(f"{name}: {exc}")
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
    print(f"Resolved: installation_id={res.installation_id} ({res.action})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
