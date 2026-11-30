"""
Outbound HTTPS client for the central ERP server (never for employee browsers).

`transport` is injectable for tests. The default uses urllib with certificate
verification enabled, NO redirects (a redirect could downgrade to http or leave
the authority's host) and a 1 MB response cap. Network failures are raised as
`AuthorityUnreachable`; a response whose body is not JSON is returned as
(status, None). Callers pass both cases to HeartbeatProcessor, which never
revokes on them - only a validly signed token can change the license state.
"""
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

Transport = Callable[[str, str, Optional[Mapping[str, Any]], float], Tuple[int, Optional[Dict[str, Any]]]]

MAX_RESPONSE_BYTES = 1_048_576
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class AuthorityUnreachable(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None  # surface 3xx as an HTTPError instead of following it


def _decode(raw: bytes) -> Optional[Dict[str, Any]]:
    if len(raw) > MAX_RESPONSE_BYTES:
        return None
    try:
        value = json.loads(raw.decode("utf-8") or "null")
    except (UnicodeDecodeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def urllib_transport(method: str, url: str, payload: Optional[Mapping[str, Any]], timeout: float):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": "application/json", "Accept": "application/json"}
    )
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, _decode(resp.read(MAX_RESPONSE_BYTES + 1))
    except urllib.error.HTTPError as exc:
        try:
            body = _decode(exc.read(MAX_RESPONSE_BYTES + 1))
        except Exception:
            body = None
        return exc.code, body
    except (urllib.error.URLError, TimeoutError, OSError, ssl.SSLError) as exc:
        raise AuthorityUnreachable(exc.__class__.__name__) from exc


def validate_base_url(base_url: str) -> str:
    parsed = urllib.parse.urlsplit(base_url)
    if parsed.scheme == "https" and parsed.hostname:
        pass
    elif parsed.scheme == "http" and parsed.hostname in _LOOPBACK_HOSTS:
        pass  # local development only
    else:
        raise ValueError("The licensing authority must be reached over HTTPS")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("The authority URL must not contain credentials, a query or a fragment")
    return base_url.rstrip("/")


class LicensingClient:
    def __init__(self, base_url: str, timeout: float = 15.0, transport: Optional[Transport] = None) -> None:
        self.base_url = validate_base_url(base_url)
        self.timeout = timeout
        self.transport = transport or urllib_transport

    def _post(self, path: str, payload: Mapping[str, Any]):
        return self.transport("POST", f"{self.base_url}{path}", payload, self.timeout)

    def activate(self, license_key: str, installation_id: str, **telemetry: Any):
        return self._post("/v1/licensing/activate", {"license_key": license_key, "installation_id": installation_id, **telemetry})

    def activate_trial(self, installation_id: str, company_name: str, **telemetry: Any):
        return self._post(
            "/v1/licensing/trial/activate", {"installation_id": installation_id, "company_name": company_name, **telemetry}
        )

    def validate(self, installation_id: str, current_token: str, **telemetry: Any):
        return self._post(
            "/v1/licensing/validate", {"installation_id": installation_id, "current_token": current_token, **telemetry}
        )
