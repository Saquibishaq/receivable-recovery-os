import hashlib
import hmac
import secrets
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from src.core.config import get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return _ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def pseudonymize_tenant_id(tenant_id: str) -> str:
    secret = get_settings().session_secret.encode("utf-8")
    return hmac.new(secret, tenant_id.encode("utf-8"), hashlib.sha256).hexdigest()[:12]


def create_signed_download_token(
    *,
    resource_type: str,
    resource_id: str,
    organization_id: str,
    ttl_seconds: int | None = None,
) -> tuple[str, int]:
    settings = get_settings()
    ttl = ttl_seconds or settings.signed_url_ttl_seconds
    expires_at = int(time.time()) + ttl
    message = f"{resource_type}:{resource_id}:{organization_id}:{expires_at}".encode()
    sig = hmac.new(
        settings.file_signing_secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()
    return f"{expires_at}.{sig}", expires_at


def verify_signed_download_token(
    *,
    token: str,
    resource_type: str,
    resource_id: str,
    organization_id: str,
) -> bool:
    parts = token.split(".", 1)
    if len(parts) != 2:
        return False
    exp_str, sig = parts
    if not exp_str.isdigit():
        return False
    expires_at = int(exp_str)
    if expires_at < int(time.time()):
        return False
    settings = get_settings()
    message = f"{resource_type}:{resource_id}:{organization_id}:{expires_at}".encode()
    expected = hmac.new(
        settings.file_signing_secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(sig, expected)
