"""Encryption of stored user data.

"srv1:" values are encrypted with the server's DATA_KEY. "e2e1:" values are encrypted with a
user's public key (by the browser or here); only the browser can open them.
"""

import base64
import hashlib
import json
import os
import re
import sys
from getpass import getpass
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import load_der_public_key
from dotenv import dotenv_values

ENV_PATH = Path(__file__).resolve().parent.parent / "hidden" / ".env"
SERVER_PREFIX = "srv1:"
E2E_PREFIX = "e2e1:"
NONCE_BYTES = 12


def has_terminal() -> bool:
    if sys.stdin is None or not sys.stdin.isatty():
        return False
    if sys.platform != "win32":
        return True
    # Windows also reports the NUL device as a terminal; only a real console has a console mode.
    import ctypes
    import msvcrt

    handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(ctypes.c_ulong())))


def load_data_key() -> bytes:
    """DATA_KEY from the environment or hidden/.env; asked for and saved there if missing."""
    key = os.getenv("DATA_KEY") or dotenv_values(ENV_PATH).get("DATA_KEY")
    if not key:
        typed = getpass("DATA_KEY: ").strip() if has_terminal() else ""
        if not typed:
            raise RuntimeError("DATA_KEY is missing")
        if re.fullmatch(r"[0-9a-fA-F]{64}", typed):
            key = typed
        else:  # Any other text is a passphrase.
            key = hashlib.scrypt(typed.encode(), salt=b"project-vocab", n=2**14, r=8, p=1, dklen=32).hex()
        # The leading newline keeps the entry separate if the file does not end with one.
        with open(ENV_PATH, "a", encoding="utf-8", newline="\n") as env_file:
            env_file.write(f"\n# Encrypts the stored user data. If it is lost, the data is lost.\nDATA_KEY={key}\n")
    # 32 bytes, written as 64 hex characters or as base64.
    return bytes.fromhex(key) if len(key) == 64 else base64.b64decode(key)


DATA_KEY = load_data_key()


def encrypt_server(text: str) -> str:
    nonce = os.urandom(NONCE_BYTES)
    sealed = AESGCM(DATA_KEY).encrypt(nonce, text.encode("utf-8"), None)
    return SERVER_PREFIX + base64.b64encode(nonce + sealed).decode("ascii")


def decrypt_server(value: str) -> str:
    raw = base64.b64decode(value.removeprefix(SERVER_PREFIX))
    return AESGCM(DATA_KEY).decrypt(raw[:NONCE_BYTES], raw[NONCE_BYTES:], None).decode("utf-8")


def decrypt_stored(value: str) -> str:
    """The value as the client gets it: server encryption removed, end-to-end values unchanged."""
    return decrypt_server(value) if value.startswith(SERVER_PREFIX) else value


def encrypt_e2e(text: str, public_key: str) -> str:
    """public_key: base64 SPKI DER of an RSA key."""
    rsa_key = load_der_public_key(base64.b64decode(public_key))
    aes_key = AESGCM.generate_key(bit_length=256)
    wrapped_key = rsa_key.encrypt(
        aes_key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
    )
    nonce = os.urandom(NONCE_BYTES)
    sealed = AESGCM(aes_key).encrypt(nonce, text.encode("utf-8"), None)
    return E2E_PREFIX + base64.b64encode(wrapped_key + nonce + sealed).decode("ascii")


def session_item(row: dict) -> dict:
    """A practice_sessions row (id, page_id, data) in the shape the client gets."""
    item = {"id": row["id"], "page_id": row["page_id"]}
    if row["data"].startswith(E2E_PREFIX):
        return {**item, "data": row["data"]}
    return {**item, **json.loads(decrypt_server(row["data"]))}
