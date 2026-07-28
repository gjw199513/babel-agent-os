import base64
import io
import json
import zipfile

import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.asymmetric import rsa

from internal.service.official_package_service import (
    BABEL_PACKAGE_MIME,
    OfficialPackageService,
    PackageImportError,
    _canonical_json,
    _sha256,
)
from internal.service.official_package_identity_service import InstallationIdentity, InstallationIdentityService


def _signed_package(*, expires_at=None, component_types=("agent",)):
    private_key = Ed25519PrivateKey.generate()
    manifest = {
        "apiVersion": "babel.agentos/v1",
        "kind": "Package",
        "metadata": {"publisher": "babel-official", "id": "demo-agent", "name": "Demo", "version": "1.0.0"},
        "entrypoints": {"default": f"{component_types[0]}:demo-0"},
        "components": [{"id": f"demo-{index}", "type": component_type, "path": "components/shared/payload.yaml", "visibility": "public"} for index, component_type in enumerate(component_types)],
        "configuration": [],
    }
    entitlement = {
        "package_id": "demo-agent",
        "version": "1.0.0",
        "claim_id": "claim-1",
        "entitlement_type": "lead",
        "expires_at": expires_at,
    }
    files = {
        "mimetype": BABEL_PACKAGE_MIME.encode(),
        "babel.yaml": yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False).encode(),
        "META-INF/entitlement.json": _canonical_json(entitlement),
        "components/shared/payload.yaml": b"mode: chat_service\n",
    }
    file_manifest = [
        {"path": path, "mediaType": "application/octet-stream", "size": len(content), "sha256": _sha256(content)}
        for path, content in sorted(files.items())
    ]
    signed_payload = {
        "format": "babel.agentos.package-signature/v1",
        "babel_yaml_sha256": _sha256(files["babel.yaml"]),
        "files": file_manifest,
        "entitlement_sha256": _sha256(_canonical_json(entitlement)),
    }
    signature = {
        "algorithm": "Ed25519",
        "signing_key_id": "test",
        "signature": base64.urlsafe_b64encode(private_key.sign(_canonical_json(signed_payload))).decode().rstrip("="),
    }
    files["META-INF/files.json"] = _canonical_json(file_manifest)
    files["META-INF/signature.json"] = _canonical_json(signature)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        info = zipfile.ZipInfo("mimetype")
        info.compress_type = zipfile.ZIP_STORED
        archive.writestr(info, files.pop("mimetype"))
        for path, content in files.items():
            archive.writestr(path, content)
    return output.getvalue(), private_key.public_key().public_bytes_raw()


def _service():
    return OfficialPackageService.__new__(OfficialPackageService)


def test_parse_signed_babelpkg_and_validate_components():
    payload, public_key = _signed_package()
    parsed = _service().parse_bytes(payload, trusted_keys={"test": public_key})
    assert parsed.package_id == "demo-agent"
    assert parsed.component_descriptors[0]["type"] == "agent"
    assert parsed.entitlement["entitlement_type"] == "lead"


def test_parse_one_package_with_all_unified_component_types():
    payload, public_key = _signed_package(component_types=("agent", "workflow", "skill", "plugin", "tool", "mcp", "cli"))
    parsed = _service().parse_bytes(payload, trusted_keys={"test": public_key})
    assert {item["type"] for item in parsed.component_descriptors} == {"agent", "workflow", "skill", "plugin", "tool", "mcp", "cli"}


def test_tampered_payload_is_rejected():
    payload, public_key = _signed_package()
    changed = payload.replace(b"mode: chat_service", b"mode: chat_servicX")
    with pytest.raises(PackageImportError):
        _service().parse_bytes(bytes(changed), trusted_keys={"test": public_key})


def test_untrusted_key_is_rejected():
    payload, _ = _signed_package()
    with pytest.raises(PackageImportError, match="签名密钥"):
        _service().parse_bytes(payload, trusted_keys={"other": b"0" * 32})


def test_trial_jwe_round_trip_uses_rsa_oaep_and_a256gcm():
    identity = InstallationIdentity(Ed25519PrivateKey.generate(), rsa.generate_private_key(public_exponent=65537, key_size=2048))
    protected = base64.urlsafe_b64encode(_canonical_json({"alg": "RSA-OAEP-256", "enc": "A256GCM"})).decode().rstrip("=")
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.asymmetric.padding import MGF1, OAEP
    from cryptography.hazmat.primitives.hashes import SHA256
    import os

    content_key = os.urandom(32)
    iv = os.urandom(12)
    encrypted_key = identity.encryption_private_key.public_key().encrypt(content_key, OAEP(mgf=MGF1(algorithm=SHA256()), algorithm=SHA256(), label=None))
    encrypted = AESGCM(content_key).encrypt(iv, b"trial payload", protected.encode("ascii"))
    compact = ".".join([protected, *(base64.urlsafe_b64encode(item).decode().rstrip("=") for item in (encrypted_key, iv, encrypted[:-16], encrypted[-16:]))])
    assert InstallationIdentityService().decrypt_jwe(compact, identity) == b"trial payload"
