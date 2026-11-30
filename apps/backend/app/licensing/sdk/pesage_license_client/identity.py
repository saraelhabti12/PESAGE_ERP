"""
Installation identity: ONE UUIDv4 per central ERP server, dual-persisted.

  database  erp_licensing_state.installation_id   (runtime truth for all workers)
  disk      /app/data/installation.id             (host anchor, persistent volume)

Each location is in exactly one of three states:
  ABSENT   database: NULL            disk: the file does not exist
  VALID    a canonical UUID (8-4-4-4-12 hex, case-insensitive, optional trailing newline), not nil
  CORRUPT  anything else: an EXISTING EMPTY file, whitespace, junk, several lines, nil
           UUID, non-canonical spellings ("{...}", "urn:uuid:...", 32 hex without hyphens),
           an empty string in the database. CORRUPT is NEVER treated as ABSENT.

Boot rules (design section 5.1):
  either side CORRUPT   -> IdentityCorruptError (source="disk"|"database"): HALT
  both ABSENT           -> generate once, store in DB (compare-and-set), then disk
  DB only               -> volume was recreated: copy DB value to disk
  disk only             -> database was restored/recreated: copy disk value to DB
  both equal            -> OK
  both VALID, differ    -> IdentityConflictError: HALT. Never auto-resolve.
  unreadable location   -> IdentityStorageError: HALT

An existing ID is NEVER regenerated or overwritten automatically. Only
`resolve_conflict()` - an explicit administrator action - may overwrite one
side with the other.

Concurrency: the disk file is only ever created complete. The content is
written and fsync'ed to a temporary file, then published with link(2), which
fails if the target already exists (no clobbering, no partially written file is
ever visible). On filesystems without hard links a fallback creates the file with
O_CREAT|O_EXCL; there a reader racing the writer could briefly see an empty file,
so an empty file is re-read for a short settle period before being declared CORRUPT.
"""
import logging
import os
import re
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .errors import IdentityConflictError, IdentityCorruptError, IdentityStorageError
from .store import LicenseStateStore

logger = logging.getLogger("pesage_license_client.identity")

_CANONICAL = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
EMPTY_FILE_SETTLE_SECONDS = 0.5


def parse_installation_id(value: str, source: str) -> str:
    """Return the canonical lowercase UUID or raise IdentityCorruptError."""
    if not isinstance(value, str):
        raise IdentityCorruptError(f"{source} installation ID is not text", source=source)
    text = value.rstrip("\r\n")
    if not _CANONICAL.match(text):
        shown = "empty" if not text.strip() else "malformed"
        raise IdentityCorruptError(f"{source} installation ID is {shown}", source=source)
    parsed = uuid.UUID(text)
    if parsed.int == 0:
        raise IdentityCorruptError(f"{source} installation ID is the nil UUID", source=source)
    return str(parsed)


@dataclass(frozen=True)
class IdentityResult:
    installation_id: str
    action: str  # GENERATED | SYNCED_TO_DISK | SYNCED_TO_DB | VERIFIED | RESOLVED_*


class InstallationIdentity:
    def __init__(self, store: LicenseStateStore, disk_path: Path, empty_settle_seconds: float = EMPTY_FILE_SETTLE_SECONDS) -> None:
        self.store = store
        self.disk_path = Path(disk_path)
        self.empty_settle_seconds = empty_settle_seconds

    # -- reading -----------------------------------------------------------
    def _read_raw(self) -> Optional[str]:
        try:
            with open(self.disk_path, "r", encoding="utf-8") as fh:
                return fh.read(256)
        except FileNotFoundError:
            return None
        except (IsADirectoryError, PermissionError, UnicodeDecodeError, OSError) as exc:
            if isinstance(exc, UnicodeDecodeError):
                raise IdentityCorruptError("disk installation ID is not valid text", source="disk") from exc
            raise IdentityStorageError(f"cannot read {self.disk_path}: {exc.__class__.__name__}") from exc

    def read_disk(self) -> Optional[str]:
        """None ONLY if the file does not exist. Empty/malformed -> IdentityCorruptError."""
        raw = self._read_raw()
        if raw is None:
            return None
        deadline = time.monotonic() + self.empty_settle_seconds
        while raw == "" and time.monotonic() < deadline:  # O_EXCL fallback writer may be mid-write
            time.sleep(0.02)
            raw = self._read_raw()
            if raw is None:
                return None
        return parse_installation_id(raw, "disk")

    def read_db(self) -> Optional[str]:
        """None ONLY if the column is NULL. Empty string/malformed -> IdentityCorruptError."""
        value = self.store.get_installation_id()
        if value is None:
            return None
        return parse_installation_id(value, "database")

    # -- writing -----------------------------------------------------------
    def _fsync_dir(self) -> None:
        try:
            dir_fd = os.open(str(self.disk_path.parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass

    def _create_disk_exclusive(self, installation_id: str) -> bool:
        """Create the file only if it does not exist. Returns False if it already existed."""
        try:
            self.disk_path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".installation.", dir=str(self.disk_path.parent))
        except OSError as exc:
            raise IdentityStorageError(f"cannot write in {self.disk_path.parent}: {exc.__class__.__name__}") from exc
        created = False
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(installation_id + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            try:
                os.link(tmp, self.disk_path)
                created = True
            except FileExistsError:
                created = False
            except OSError:
                created = self._create_with_o_excl(installation_id)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        if created:
            self._fsync_dir()
        return created

    def _create_with_o_excl(self, installation_id: str) -> bool:
        try:
            fd = os.open(str(self.disk_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            return False
        except OSError as exc:
            raise IdentityStorageError(f"cannot create {self.disk_path}: {exc.__class__.__name__}") from exc
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(installation_id + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        return True

    def _replace_disk(self, installation_id: str) -> None:
        """Administrator resolution only: atomically replace the file."""
        try:
            self.disk_path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".installation.", dir=str(self.disk_path.parent))
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(installation_id + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.disk_path)
        except OSError as exc:
            raise IdentityStorageError(f"cannot replace {self.disk_path}: {exc.__class__.__name__}") from exc
        self._fsync_dir()

    # -- boot ------------------------------------------------------------
    def load_or_initialize(self) -> IdentityResult:
        db_value = self.read_db()
        disk_value = self.read_disk()

        if db_value and disk_value:
            if db_value != disk_value:
                logger.critical("Installation identity conflict: database=%s disk=%s", db_value, disk_value)
                raise IdentityConflictError(
                    f"Installation ID conflict (database={db_value}, disk={disk_value}). "
                    "Startup halted. An administrator must run the explicit resolution command."
                )
            return IdentityResult(db_value, "VERIFIED")

        if db_value:  # disk ABSENT
            created = self._create_disk_exclusive(db_value)
            self._assert_consistent()
            return IdentityResult(db_value, "SYNCED_TO_DISK" if created else "VERIFIED")

        if disk_value:  # database NULL
            stored = self.store.set_installation_id_if_absent(disk_value)
            stored_parsed = parse_installation_id(stored, "database") if stored is not None else None
            if stored_parsed != disk_value:
                raise IdentityConflictError(f"Installation ID conflict (database={stored_parsed}, disk={disk_value})")
            return IdentityResult(disk_value, "SYNCED_TO_DB")

        # Both ABSENT: brand-new server. Compare-and-set makes concurrent workers agree.
        candidate = str(uuid.uuid4())
        winner_raw = self.store.set_installation_id_if_absent(candidate)
        winner = parse_installation_id(winner_raw, "database") if winner_raw is not None else None
        if winner is None:
            raise IdentityStorageError("database did not persist the installation ID")
        self._create_disk_exclusive(winner)
        self._assert_consistent()
        return IdentityResult(winner, "GENERATED" if winner == candidate else "VERIFIED")

    def _assert_consistent(self) -> None:
        db_value = self.read_db()
        disk_value = self.read_disk()
        if db_value is None or disk_value is None:
            raise IdentityStorageError("installation ID was not persisted in both locations")
        if db_value != disk_value:
            raise IdentityConflictError(f"Installation ID conflict (database={db_value}, disk={disk_value})")

    # -- explicit administrator action ---------------------------------
    def resolve_conflict(self, use: str, confirm: bool = False) -> IdentityResult:
        """
        use="db":   keep the database ID, rewrite the disk file (also repairs a corrupt file)
        use="disk": keep the disk ID, rewrite the database (clears the stored token;
                    the server must re-activate or re-validate; also repairs a corrupt DB value)
        """
        if not confirm:
            raise ValueError("resolve_conflict requires confirm=True (explicit administrator decision)")
        if use == "db":
            value = self.read_db()
            if not value:
                raise ValueError("database holds no installation ID")
            self._replace_disk(value)
            logger.warning("Installation identity resolved by administrator: kept DATABASE id %s", value)
            return IdentityResult(value, "RESOLVED_USE_DB")
        if use == "disk":
            value = self.read_disk()
            if not value:
                raise ValueError("disk holds no installation ID")
            self.store.overwrite_installation_id(value)
            logger.warning("Installation identity resolved by administrator: kept DISK id %s", value)
            return IdentityResult(value, "RESOLVED_USE_DISK")
        raise ValueError("use must be 'db' or 'disk'")
