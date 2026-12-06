import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.contrib.auth.hashers import check_password, make_password


_MFA_SIGNER = TimestampSigner(salt="bizentrix-mfa-login-v1")


def generate_totp_secret() -> str:
    """Generate a 160-bit Base32 RFC 6238 secret compatible with Google Authenticator / Authy."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def build_otpauth_uri(*, email: str, secret: str, issuer: str = "Bizentrix SalesOS") -> str:
    label = quote(f"{issuer}:{email}")
    iss = quote(issuer)
    return f"otpauth://totp/{label}?secret={secret}&issuer={iss}&algorithm=SHA1&digits=6&period=30"


def _totp_at(secret: str, counter: int, digits: int = 6) -> str:
    padded = secret.strip().upper()
    padded += "=" * ((8 - len(padded) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10**digits)).zfill(digits)


def verify_totp_code(secret: str, code: str, window: int = 1) -> bool:
    if not secret or not code:
        return False
    cleaned = str(code).strip().replace(" ", "")
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False
    now_counter = int(time.time() // 30)
    for drift in range(-window, window + 1):
        expected = _totp_at(secret, now_counter + drift)
        if hmac.compare_digest(expected, cleaned):
            return True
    return False


def generate_backup_codes(count: int = 8) -> tuple[list[str], list[str]]:
    """Return (plaintext_codes_to_show_once, hashed_codes_to_store)."""
    plain = [f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}" for _ in range(count)]
    hashed = [make_password(c) for c in plain]
    return plain, hashed


def verify_and_consume_backup_code(user, code: str) -> bool:
    cleaned = str(code or "").strip().upper()
    stored = list(user.mfa_backup_codes or [])
    for idx, hashed in enumerate(stored):
        if check_password(cleaned, hashed):
            stored.pop(idx)
            user.mfa_backup_codes = stored
            user.save(update_fields=["mfa_backup_codes"])
            return True
    return False


def issue_mfa_challenge_token(user_id: str) -> str:
    return _MFA_SIGNER.sign(str(user_id))


def verify_mfa_challenge_token(token: str, max_age_seconds: int = 300) -> str | None:
    try:
        return _MFA_SIGNER.unsign(token, max_age=max_age_seconds)
    except (BadSignature, SignatureExpired):
        return None
