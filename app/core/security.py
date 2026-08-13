import hashlib
import secrets
from base64 import urlsafe_b64decode, urlsafe_b64encode

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return "$".join(
        (
            "scrypt",
            str(SCRYPT_N),
            str(SCRYPT_R),
            str(SCRYPT_P),
            urlsafe_b64encode(salt).decode(),
            urlsafe_b64encode(digest).decode(),
        )
    )


def verify_password(password_hash: str, password: str) -> bool:
    try:
        algorithm, n, r, p, encoded_salt, encoded_digest = password_hash.split("$")
        if algorithm != "scrypt":
            return False
        salt = urlsafe_b64decode(encoded_salt)
        expected = urlsafe_b64decode(encoded_digest)
        actual = hashlib.scrypt(password.encode(), salt=salt, n=int(n), r=int(r), p=int(p))
        return secrets.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def new_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def tokens_match(left: str, right_hash: str) -> bool:
    return secrets.compare_digest(hash_token(left), right_hash)
