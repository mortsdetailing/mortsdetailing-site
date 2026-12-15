"""Password hashing (PBKDF2-SHA256) and basic strength checks. Standard library only."""
import hashlib
import hmac
import json
import os
import secrets
import urllib.request

ITER = 600_000  # OWASP guidance for PBKDF2-HMAC-SHA256
COMMON = {
    "password", "password1", "password12", "password123", "passw0rd123", "1234567890", "12345678910",
    "qwertyuiop", "qwerty12345", "letmein1234", "iloveyou123", "welcome1234", "administrator",
    "abc1234567", "1q2w3e4r5t", "0123456789", "password1234", "changeme123", "detailing123",
}


def hash_password(password):
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITER)
    return f"pbkdf2${ITER}${salt.hex()}${dk.hex()}"


def verify_password(password, stored):
    try:
        _, it, salt, want = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(dk.hex(), want)
    except Exception:
        return False


def dummy_verify(password):
    """Same work as a real check, so unknown emails take as long as known ones."""
    hashlib.pbkdf2_hmac("sha256", password.encode(), b"x" * 16, ITER)


def strength_error(password, email):
    if len(password) < 10:
        return "Use at least 10 characters."
    if len(password) > 128:
        return "That password is too long (128 characters max)."
    low = password.lower()
    local = email.split("@")[0].lower()
    if low in COMMON or low == email.lower() or (len(local) >= 4 and local in low):
        return "That password is too easy to guess. Try a longer, unique one."
    if len(set(password)) < 5:
        return "Use a mix of different characters."
    if pwned(password):
        return "That password has appeared in known data breaches. Please choose another."
    return None


def pwned(password):
    """Have I Been Pwned range check: only the first 5 characters of a SHA-1 hash leave the server.
    Fails open (returns False) if the service can't be reached."""
    try:
        sha = hashlib.sha1(password.encode()).hexdigest().upper()
        req = urllib.request.Request("https://api.pwnedpasswords.com/range/" + sha[:5],
                                     headers={"Add-Padding": "true", "User-Agent": "mortsdetailing"})
        with urllib.request.urlopen(req, timeout=4) as r:
            body = r.read().decode()
        for line in body.splitlines():
            suffix, _, count = line.partition(":")
            if suffix == sha[5:] and int(count or 0) > 0:
                return True
    except Exception:
        pass
    return False
