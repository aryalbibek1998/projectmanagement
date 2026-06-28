import base64
import hashlib
import hmac
import json
import time

from django.conf import settings
from django.contrib.auth.models import User


JWT_ALGORITHM = "HS256"
JWT_TTL_SECONDS = 60 * 60 * 8


def _b64_encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64_decode(value):
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _sign(message):
    return _b64_encode(hmac.new(settings.SECRET_KEY.encode(), message.encode(), hashlib.sha256).digest())


def create_token(user):
    now = int(time.time())
    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    payload = {
        "sub": user.id,
        "username": user.username,
        "is_superuser": user.is_superuser,
        "iat": now,
        "exp": now + JWT_TTL_SECONDS,
    }
    head = _b64_encode(json.dumps(header, separators=(",", ":")).encode())
    body = _b64_encode(json.dumps(payload, separators=(",", ":")).encode())
    signature = _sign(f"{head}.{body}")
    return f"{head}.{body}.{signature}", payload["exp"]


def authenticate_token(token):
    try:
        head, body, signature = token.split(".")
        expected = _sign(f"{head}.{body}")
        if not hmac.compare_digest(signature, expected):
            return None
        payload = json.loads(_b64_decode(body))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return User.objects.filter(pk=payload.get("sub"), is_active=True).first()
    except Exception:
        return None
