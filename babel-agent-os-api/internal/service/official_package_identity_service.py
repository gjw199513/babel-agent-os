#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Anonymous installation identity and trial JWE handling.

The identity is deliberately separate from the package database.  Trial
execution needs possession of two private keys: Ed25519 proves the installer
owns the installation and RSA unwraps the per-package content key.  On
macOS the private material is stored in Keychain; on Linux the Secret Service
backend is used.  If neither secure backend is available, trial redemption is
refused instead of silently falling back to a plaintext file.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import subprocess
from dataclasses import dataclass
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.asymmetric.padding import MGF1, OAEP
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat, load_der_private_key

from internal.exception import ValidateErrorException


class InstallationIdentityUnavailable(ValidateErrorException):
    """The platform cannot provide a secure private-key store."""


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


@dataclass(frozen=True)
class InstallationIdentity:
    signing_private_key: Ed25519PrivateKey
    encryption_private_key: RSAPrivateKey

    @property
    def signing_public_key(self) -> bytes:
        return self.signing_private_key.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)

    @property
    def encryption_public_key(self) -> bytes:
        return self.encryption_private_key.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)

    @property
    def signing_public_key_hash(self) -> str:
        return _sha256(self.signing_public_key)

    @property
    def encryption_public_key_hash(self) -> str:
        return _sha256(self.encryption_public_key)

    def public_payload(self) -> dict[str, str]:
        return {
            "signing_public_key": _b64(self.signing_public_key),
            "encryption_public_key": _b64(self.encryption_public_key),
            "signing_public_key_sha256": self.signing_public_key_hash,
            "encryption_public_key_sha256": self.encryption_public_key_hash,
        }

    def proof(self, challenge: str, *, code: str, client_version: str, os_name: str, arch: str) -> str:
        payload = {
            "challenge": challenge,
            "code": code,
            "client_version": client_version,
            "os": os_name,
            "arch": arch,
            **self.public_payload(),
        }
        return _b64(self.signing_private_key.sign(_canonical(payload)))


class _SecureStore:
    service = "BabelAgentOS.installation"

    @classmethod
    def _account(cls) -> str:
        return os.getenv("USER") or os.getenv("USERNAME") or "babel-agent-os"

    @classmethod
    def read(cls, name: str) -> bytes | None:
        system = platform.system()
        try:
            if system == "Darwin":
                result = subprocess.run(["/usr/bin/security", "find-generic-password", "-a", cls._account(), "-s", f"{cls.service}.{name}", "-w"], capture_output=True, text=True, check=False, timeout=5)
                return result.stdout.strip().encode("utf-8") if result.returncode == 0 and result.stdout.strip() else None
            if system == "Linux" and subprocess.call(["/bin/sh", "-c", "command -v secret-tool >/dev/null 2>&1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
                result = subprocess.run(["secret-tool", "lookup", "service", cls.service, "name", name], capture_output=True, text=True, check=False, timeout=5)
                return result.stdout.strip().encode("utf-8") if result.returncode == 0 and result.stdout.strip() else None
        except (OSError, subprocess.SubprocessError):
            return None
        return None

    @classmethod
    def write(cls, name: str, value: bytes) -> None:
        system = platform.system()
        try:
            if system == "Darwin":
                result = subprocess.run(["/usr/bin/security", "add-generic-password", "-U", "-a", cls._account(), "-s", f"{cls.service}.{name}", "-w", value.decode("utf-8")], capture_output=True, text=True, check=False, timeout=5)
                if result.returncode == 0:
                    return
            elif system == "Linux" and subprocess.call(["/bin/sh", "-c", "command -v secret-tool >/dev/null 2>&1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
                result = subprocess.run(["secret-tool", "store", "--label", f"{cls.service}.{name}", "service", cls.service, "name", name], input=value, capture_output=True, check=False, timeout=5)
                if result.returncode == 0:
                    return
        except (OSError, subprocess.SubprocessError):
            pass
        raise InstallationIdentityUnavailable("当前系统没有可用的安全存储，无法创建试用安装身份")


class InstallationIdentityService:
    """Loads or creates the two-key anonymous installation identity."""

    SIGNING_NAME = "signing-private-der"
    ENCRYPTION_NAME = "encryption-private-der"

    @staticmethod
    def _secret_name(kind: str, coordinate: str) -> str:
        return f"{kind}-{hashlib.sha256(coordinate.encode('utf-8')).hexdigest()}"

    def read_secret(self, kind: str, coordinate: str) -> str | None:
        raw = _SecureStore.read(self._secret_name(kind, coordinate))
        return raw.decode("utf-8") if raw else None

    def write_secret(self, kind: str, coordinate: str, value: str) -> None:
        _SecureStore.write(self._secret_name(kind, coordinate), value.encode("utf-8"))

    def get_or_create(self) -> InstallationIdentity:
        signing_raw = _SecureStore.read(self.SIGNING_NAME)
        encryption_raw = _SecureStore.read(self.ENCRYPTION_NAME)
        if signing_raw and encryption_raw:
            try:
                signing = load_der_private_key(_unb64(signing_raw.decode("ascii")), password=None)
                encryption = load_der_private_key(_unb64(encryption_raw.decode("ascii")), password=None)
                if isinstance(signing, Ed25519PrivateKey) and isinstance(encryption, RSAPrivateKey):
                    return InstallationIdentity(signing, encryption)
            except (ValueError, TypeError):
                pass
            raise InstallationIdentityUnavailable("安全存储中的试用安装身份无效")
        signing = Ed25519PrivateKey.generate()
        encryption = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        signing_bytes = signing.private_bytes(Encoding.DER, PrivateFormat.PKCS8, NoEncryption())
        encryption_bytes = encryption.private_bytes(Encoding.DER, PrivateFormat.PKCS8, NoEncryption())
        _SecureStore.write(self.SIGNING_NAME, _b64(signing_bytes).encode("ascii"))
        try:
            _SecureStore.write(self.ENCRYPTION_NAME, _b64(encryption_bytes).encode("ascii"))
        except Exception:
            # Do not leave a half-created installation identity.
            raise
        return InstallationIdentity(signing, encryption)

    def validate_entitlement(self, entitlement: dict[str, Any], identity: InstallationIdentity | None = None) -> InstallationIdentity | None:
        if str(entitlement.get("entitlement_type") or "") != "lead" and not entitlement.get("installation_signing_public_key_sha256"):
            return None
        identity = identity or self.get_or_create()
        signing_hash = str(entitlement.get("installation_signing_public_key_sha256") or "")
        encryption_hash = str(entitlement.get("installation_encryption_public_key_sha256") or "")
        if signing_hash != identity.signing_public_key_hash or encryption_hash != identity.encryption_public_key_hash:
            raise InstallationIdentityUnavailable("官方试用包与当前安装身份不匹配")
        return identity

    def decrypt_jwe(self, compact: str, identity: InstallationIdentity) -> bytes:
        parts = compact.split(".")
        if len(parts) != 5:
            raise ValidateErrorException("官方试用载荷格式无效")
        protected, encrypted_key, iv, ciphertext, tag = (_unb64(item) for item in parts)
        try:
            header = json.loads(protected)
            if header.get("alg") != "RSA-OAEP-256" or header.get("enc") != "A256GCM":
                raise ValueError("unsupported JWE algorithms")
            content_key = identity.encryption_private_key.decrypt(encrypted_key, OAEP(mgf=MGF1(algorithm=SHA256()), algorithm=SHA256(), label=None))
            return AESGCM(content_key).decrypt(iv, ciphertext + tag, parts[0].encode("ascii"))
        except Exception as exc:
            raise ValidateErrorException("官方试用载荷解封失败") from exc
