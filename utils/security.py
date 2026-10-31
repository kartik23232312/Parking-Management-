"""
ParkSmart — Cryptographic Security Module
========================================
Implements secure password hashing with salt using PBKDF2-HMAC-SHA256.
Never stores passwords in plaintext. Complies with industry security standards.
"""

import hashlib
import secrets
import hmac

PBKDF2_ITERATIONS = 100_000
HASH_ALGORITHM = "sha256"


def generate_salt(length: int = 16) -> str:
    """Generates a cryptographically secure random hexadecimal salt."""
    return secrets.token_hex(length)


def hash_password(password: str, salt: str) -> str:
    """
    Hashes a password using PBKDF2-HMAC-SHA256 with 100,000 iterations.
    Returns the hexadecimal digest string.
    """
    if not password:
        raise ValueError("Password cannot be empty for hashing.")
    if not salt:
        raise ValueError("Salt cannot be empty for hashing.")

    key = hashlib.pbkdf2_hmac(
        hash_name=HASH_ALGORITHM,
        password=password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        iterations=PBKDF2_ITERATIONS
    )
    return key.hex()


def verify_password(plain_password: str, stored_hash: str, salt: str) -> bool:
    """
    Verifies a plaintext password against the stored PBKDF2 hash using constant-time comparison
    to prevent timing attacks.
    """
    if not plain_password or not stored_hash or not salt:
        return False

    computed_hash = hash_password(plain_password, salt)
    return hmac.compare_digest(computed_hash, stored_hash)

