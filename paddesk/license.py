"""PadDesk Pro licenses: a small signed text that is checked offline (no account, no internet).

    PADDESK-<payload in base64url>.<Ed25519 signature in base64url>

payload = {"v": 1, "id": "…", "email": "…", "name": "…", "plan": "pro" | "team", "issued": "YYYY-MM-DD", "major": 3}

Only the public key lives here. The private key that signs licenses stays with the seller
(PadDesk-Pro/tools/keygen.py) and is never published.
"""
import base64
import json

from . import VERSION

# Replaced by PadDesk-Pro/tools/keygen.py --write-core. Empty = no license can be activated yet.
PUBLIC_KEY = "XTI17ZdDKpoh4zWog4R3etcRh4PViqAzBnxH8BiKV-4"


class LicenseError(ValueError):
    pass


def _b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def parse(key):
    key = "".join(str(key or "").split())
    if not key.startswith("PADDESK-") or "." not in key:
        raise LicenseError("Formato de licencia no válido / invalid license format")
    body, sig = key[8:].rsplit(".", 1)
    try:
        payload = json.loads(_b64d(body).decode("utf-8"))
        signature = _b64d(sig)
    except Exception:
        raise LicenseError("Licencia dañada / corrupted license")
    return body, payload, signature


def verify(key, public_key=None):
    """Returns the license payload, or raises LicenseError with a message for the user."""
    pub = public_key if public_key is not None else PUBLIC_KEY
    if not pub:
        raise LicenseError("Esta copia de PadDesk aún no acepta licencias / this build doesn't accept licenses yet")
    body, payload, signature = parse(key)
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        raise LicenseError("Falta el paquete cryptography (pip install cryptography)")
    try:
        Ed25519PublicKey.from_public_bytes(_b64d(pub)).verify(signature, body.encode("ascii"))
    except InvalidSignature:
        raise LicenseError("La licencia no es auténtica / license signature is not valid")
    if payload.get("v") != 1 or payload.get("plan") not in ("pro", "team"):
        raise LicenseError("Licencia de otro tipo / unsupported license")
    major = int(VERSION.split(".")[0])
    if int(payload.get("major", 0)) < major:
        raise LicenseError("Tu licencia es para PadDesk %s.x; esta es la %s / license is for an older major version"
                           % (payload.get("major"), VERSION))
    return payload
