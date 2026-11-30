"""
Trusted public-key ring (the ERP's root of trust).

Keys enter the ring ONLY from files shipped inside the ERP release (pinned at
build time, Decision 3). Keys published by the authority's /public-keys
endpoint are accepted only if their SHA-256 fingerprint is already pinned, so a
network attacker can never inject a key.

The ring refuses to load anything that looks like a private key: the ERP (and
a fortiori employee browsers) must never hold a signing key.
"""
import hashlib
from pathlib import Path
from typing import Dict, Iterable, Iterator, Mapping, Optional, Set

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from .errors import KeyRingError


def _load_public(pem: str) -> ed25519.Ed25519PublicKey:
    if "PRIVATE KEY" in pem:
        raise KeyRingError("Refusing to load a PRIVATE key into the ERP trust ring")
    try:
        key = serialization.load_pem_public_key(pem.encode("utf-8"))
    except Exception as exc:
        raise KeyRingError("Invalid public key PEM") from exc
    if not isinstance(key, ed25519.Ed25519PublicKey):
        raise KeyRingError("Only Ed25519 public keys are accepted")
    return key


def fingerprint(public_key: ed25519.Ed25519PublicKey) -> str:
    raw = public_key.public_bytes(encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
    return hashlib.sha256(raw).hexdigest()


class TrustedKeyRing:
    def __init__(self) -> None:
        self._keys: Dict[str, ed25519.Ed25519PublicKey] = {}

    # -- construction from pinned material ------------------------------
    @classmethod
    def from_pems(cls, pems: Mapping[str, str]) -> "TrustedKeyRing":
        ring = cls()
        for kid, pem in pems.items():
            ring.add_pinned(kid, pem)
        return ring

    @classmethod
    def from_directory(cls, directory: Path) -> "TrustedKeyRing":
        """Load `<kid>.pem` or `<kid>_public.pem` files shipped with the ERP release."""
        ring = cls()
        directory = Path(directory)
        for path in sorted(directory.glob("*.pem")):
            kid = path.stem[: -len("_public")] if path.stem.endswith("_public") else path.stem
            ring.add_pinned(kid, path.read_text(encoding="utf-8"))
        if not ring._keys:
            raise KeyRingError(f"No trusted public keys found in {directory}")
        return ring

    def add_pinned(self, kid: str, pem: str) -> None:
        key = _load_public(pem)
        existing = self._keys.get(kid)
        if existing is not None and fingerprint(existing) != fingerprint(key):
            raise KeyRingError(f"Conflicting pinned keys for kid '{kid}'")
        self._keys[kid] = key

    # -- published keys: accepted only when already pinned by fingerprint --
    def accept_published_keys(self, published: Iterable[Mapping], pinned_fingerprints: Set[str]) -> Set[str]:
        """
        Add keys from the authority's /public-keys response whose fingerprint is
        in `pinned_fingerprints` (shipped in the ERP release). Returns the kids
        accepted; every other key is ignored.
        """
        accepted: Set[str] = set()
        pins = {p.lower() for p in pinned_fingerprints}
        for item in published:
            try:
                key = _load_public(str(item["public_key_pem"]))
                kid = str(item["kid"])
            except Exception:
                continue
            if fingerprint(key) in pins and (kid not in self._keys or fingerprint(self._keys[kid]) == fingerprint(key)):
                self._keys[kid] = key
                accepted.add(kid)
        return accepted

    # -- lookup ---------------------------------------------------------
    def get(self, kid: str) -> Optional[ed25519.Ed25519PublicKey]:
        return self._keys.get(kid)

    def fingerprints(self) -> Dict[str, str]:
        return {kid: fingerprint(k) for kid, k in self._keys.items()}

    def __contains__(self, kid: object) -> bool:
        return kid in self._keys

    def __iter__(self) -> Iterator[str]:
        return iter(self._keys)

    def __len__(self) -> int:
        return len(self._keys)
