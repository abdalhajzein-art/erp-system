import base64
import hashlib
import hmac
import secrets
import struct
import time


def generate_totp_secret(length=20):
    raw = secrets.token_bytes(length)
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def totp_provisioning_uri(secret, account_name, issuer="DNA ERP"):
    label = f"{issuer}:{account_name}"
    return (
        "otpauth://totp/"
        + label.replace(" ", "%20").replace("@", "%40")
        + f"?secret={secret}&issuer={issuer.replace(' ', '%20')}&digits=6&period=30"
    )


def verify_totp(secret, code, timestamp=None, window=1):
    if not secret or not code:
        return False
    code = "".join(ch for ch in str(code) if ch.isdigit())
    if len(code) != 6:
        return False
    timestamp = int(timestamp or time.time())
    counter = timestamp // 30
    padding = "=" * ((8 - len(secret) % 8) % 8)
    try:
        key = base64.b32decode(secret.upper() + padding)
    except Exception:
        return False
    for delta in range(-window, window + 1):
        counter_bytes = struct.pack(">Q", counter + delta)
        digest = hmac.new(key, counter_bytes, hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
        candidate = f"{value % 1000000:06d}"
        if hmac.compare_digest(candidate, code):
            return True
    return False
