#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""`.babelpkg` validation, atomic installation and execution authorization.

The importer deliberately treats the local database as a projection.  Every
execution check re-reads the installed package, verifies its file manifest and
the server signature, then applies the signed expiry policy.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

import yaml
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from flask import current_app
from injector import inject
from sqlalchemy import desc

from internal.exception import ForbiddenException, NotFoundException, ValidateErrorException
from internal.model import (
    ConfigurationFieldDefinition,
    ConfigurationTemplate,
    InstalledPackage,
    InstalledPackageComponent,
    InstalledPackageDependency,
    PackageProjectionBinding,
    PackageInstallJob,
    Tool,
    ToolProvider,
    UserConfigurationProfile,
    UserConfigurationValue,
)
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .official_package_identity_service import InstallationIdentity, InstallationIdentityService


BABEL_PACKAGE_MIME = "application/vnd.babel-agent-os.package+zip"
BABEL_PACKAGE_API_VERSION = "babel.agentos/v1"
SUPPORTED_COMPONENT_TYPES = {"agent", "workflow", "skill", "tool", "plugin", "mcp", "cli"}
SUPPORTED_PROTECTION_MODES = {"none", "sealed-trial"}
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 1024 * 1024 * 1024
MAX_FILE_BYTES = 256 * 1024 * 1024
MAX_FILES = 10_000
MAX_COMPRESSION_RATIO = 100


class PackageImportError(ValidateErrorException):
    """A package cannot be trusted or installed."""


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _b64decode(value: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, TypeError) as exc:
        raise PackageImportError("官方包签名编码无效") from exc


def _parse_time(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise PackageImportError("官方包有效期格式无效") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _version_key(version: str) -> tuple[int, ...]:
    parts = []
    for item in str(version).split("."):
        digits = "".join(char for char in item if char.isdigit())
        parts.append(int(digits or 0))
    return tuple((parts + [0, 0, 0])[:3])


def _safe_coordinate(value: Any, label: str) -> str:
    normalized = str(value or "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", normalized):
        raise PackageImportError(f"官方包 {label} 不符合稳定坐标格式")
    return normalized


def _safe_semver(value: Any, label: str) -> str:
    normalized = str(value or "")
    if not re.fullmatch(r"0|[1-9]\d{0,8}(?:\.[0-9]\d{0,8}){2}(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", normalized):
        raise PackageImportError(f"官方包 {label} 必须是 SemVer")
    return normalized


@dataclass(frozen=True)
class PackageLimits:
    max_archive_bytes: int = MAX_ARCHIVE_BYTES
    max_uncompressed_bytes: int = MAX_UNCOMPRESSED_BYTES
    max_file_bytes: int = MAX_FILE_BYTES
    max_files: int = MAX_FILES
    max_compression_ratio: int = MAX_COMPRESSION_RATIO


@dataclass(frozen=True)
class ParsedPackage:
    archive_digest: str
    publisher: str
    package_id: str
    stable_coordinate: str
    version: str
    manifest: dict[str, Any]
    entitlement: dict[str, Any]
    signature: dict[str, Any]
    files: tuple[dict[str, Any], ...]
    component_descriptors: tuple[dict[str, Any], ...]
    configuration: tuple[dict[str, Any], ...]
    dependencies: tuple[dict[str, Any], ...]
    entrypoints: dict[str, Any]
    compatibility: dict[str, Any]
    protection_mode: str
    sealed_paths: tuple[str, ...]
    signature_key_id: str
    valid_from: datetime | None
    expires_at: datetime | None


@inject
class OfficialPackageService(BaseService):
    """Owns the client-side official package boundary."""

    def __init__(self, db: SQLAlchemy):
        self.db = db
        self.identity_service = InstallationIdentityService()

    @property
    def _identity(self) -> InstallationIdentityService:
        # Unit tests construct the service with ``__new__``; keep the
        # dependency lazy while production injection still uses one instance.
        service = getattr(self, "identity_service", None)
        if service is None:
            service = InstallationIdentityService()
            self.identity_service = service
        return service

    @staticmethod
    def _trusted_keys() -> dict[str, bytes]:
        raw = os.getenv("BABEL_AGENT_OS_OFFICIAL_SIGNING_PUBLIC_KEYS", "")
        if not raw:
            key = os.getenv("BABEL_AGENT_OS_OFFICIAL_SIGNING_PUBLIC_KEY", "")
            key_id = os.getenv("BABEL_AGENT_OS_OFFICIAL_SIGNING_KEY_ID", "primary")
            return {key_id: _b64decode(key)} if key else {}
        try:
            decoded = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise PackageImportError("客户端官方签名公钥配置无效") from exc
        if not isinstance(decoded, dict):
            raise PackageImportError("客户端官方签名公钥配置必须是对象")
        return {str(key): _b64decode(str(value)) for key, value in decoded.items()}

    @staticmethod
    def _normalize_name(name: str) -> str:
        if not name or "\\" in name or name.startswith("/"):
            raise PackageImportError("包内路径无效")
        path = PurePosixPath(name)
        if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
            raise PackageImportError("包内路径越界")
        normalized = path.as_posix()
        if normalized != name:
            raise PackageImportError("包内路径必须使用规范化相对路径")
        return normalized

    def _inspect_zip(self, payload: bytes, limits: PackageLimits) -> tuple[zipfile.ZipInfo, ...]:
        if len(payload) > limits.max_archive_bytes:
            raise PackageImportError("官方包超过大小限制")
        if not payload.startswith(b"PK"):
            raise PackageImportError("官方包不是有效 ZIP 容器")
        try:
            archive = zipfile.ZipFile(__import__("io").BytesIO(payload))
            infos = tuple(archive.infolist())
        except (OSError, zipfile.BadZipFile) as exc:
            raise PackageImportError("官方包 ZIP 结构无效") from exc
        if not infos or len(infos) > limits.max_files:
            raise PackageImportError("官方包文件数量超出限制")
        names: set[str] = set()
        folded: set[str] = set()
        total = 0
        for info in infos:
            name = self._normalize_name(info.filename.rstrip("/")) if info.filename.endswith("/") else self._normalize_name(info.filename)
            if name in names or name.casefold() in folded:
                raise PackageImportError("官方包包含重复或大小写冲突路径")
            names.add(name)
            folded.add(name.casefold())
            if info.is_dir():
                continue
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise PackageImportError("官方包不允许符号链接")
            if info.file_size > limits.max_file_bytes:
                raise PackageImportError("官方包单文件超过大小限制")
            if info.compress_size and info.file_size / info.compress_size > limits.max_compression_ratio:
                raise PackageImportError("官方包压缩比超出限制")
            total += info.file_size
            if total > limits.max_uncompressed_bytes:
                raise PackageImportError("官方包解压体积超过限制")
        if infos[0].filename != "mimetype" or infos[0].compress_type != zipfile.ZIP_STORED:
            raise PackageImportError("官方包首个条目必须是未压缩 mimetype")
        try:
            mimetype = archive.read(infos[0])
        except (OSError, zipfile.BadZipFile) as exc:
            raise PackageImportError("官方包 ZIP 内容校验失败") from exc
        finally:
            archive.close()
        if mimetype != BABEL_PACKAGE_MIME.encode("ascii"):
            raise PackageImportError("官方包媒体类型不匹配")
        return infos

    def _verify_signature(
        self,
        raw_babel_yaml: bytes,
        files: list[dict[str, Any]],
        entitlement: dict[str, Any],
        signature: dict[str, Any],
        trusted_keys: dict[str, bytes],
    ) -> None:
        algorithm = signature.get("algorithm")
        key_id = str(signature.get("signing_key_id") or "")
        encoded = signature.get("signature")
        if algorithm != "Ed25519" or not key_id or not isinstance(encoded, str):
            raise PackageImportError("官方包签名声明不完整")
        key_bytes = trusted_keys.get(key_id)
        if not key_bytes:
            raise PackageImportError("官方包签名密钥版本不受信任")
        signed_payload = signature.get("signed_payload")
        if not isinstance(signed_payload, dict):
            signed_payload = {
                "format": "babel.agentos.package-signature/v1",
                "babel_yaml_sha256": _sha256(raw_babel_yaml),
                "files": files,
                "entitlement_sha256": _sha256(_canonical_json(entitlement)),
            }
        else:
            expected_files_manifest = _canonical_json({"format": "babel.agentos.package-files/v1", "files": files})
            if signed_payload.get("babel_yaml_sha256") != _sha256(raw_babel_yaml) or signed_payload.get("files_manifest_sha256") != _sha256(expected_files_manifest) or signed_payload.get("entitlement_sha256") != _sha256(_canonical_json(entitlement)):
                raise PackageImportError("官方包签名清单摘要不匹配")
        try:
            Ed25519PublicKey.from_public_bytes(key_bytes).verify(_b64decode(encoded), _canonical_json(signed_payload))
        except (InvalidSignature, ValueError) as exc:
            raise PackageImportError("官方包签名校验失败") from exc

    @staticmethod
    def _check_compatibility(compatibility: dict[str, Any]) -> None:
        if not compatibility:
            return
        declared_platforms = compatibility.get("platforms") or []
        if declared_platforms:
            if not isinstance(declared_platforms, list):
                raise PackageImportError("官方包平台兼容声明无效")
            current_os = {"darwin": "darwin", "linux": "linux", "win32": "windows"}.get(sys.platform, sys.platform)
            current_arch = os.uname().machine if hasattr(os, "uname") else os.getenv("PROCESSOR_ARCHITECTURE", "")
            matches = [item for item in declared_platforms if isinstance(item, dict) and (not item.get("os") or item.get("os") == current_os) and (not item.get("arch") or item.get("arch") == current_arch)]
            if not matches:
                raise PackageImportError("官方包与当前操作系统或架构不兼容")
        for key in ("agentOS", "node", "python"):
            if key in compatibility and not isinstance(compatibility[key], str):
                raise PackageImportError(f"官方包兼容性字段无效：{key}")

    def parse_bytes(
        self,
        payload: bytes,
        *,
        trusted_keys: dict[str, bytes] | None = None,
        limits: PackageLimits | None = None,
    ) -> ParsedPackage:
        limits = limits or PackageLimits()
        infos = self._inspect_zip(payload, limits)
        import io

        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            def read_entry(info: zipfile.ZipInfo) -> bytes:
                try:
                    return archive.read(info)
                except (OSError, zipfile.BadZipFile) as exc:
                    raise PackageImportError("官方包 ZIP 内容校验失败") from exc

            entries = {self._normalize_name(info.filename): info for info in infos if not info.is_dir()}
            required = {"mimetype", "babel.yaml", "META-INF/files.json", "META-INF/entitlement.json", "META-INF/signature.json"}
            missing = required - entries.keys()
            if missing:
                raise PackageImportError(f"官方包缺少必要文件：{', '.join(sorted(missing))}")
            raw_yaml = read_entry(entries["babel.yaml"])
            raw_files = read_entry(entries["META-INF/files.json"])
            raw_entitlement = read_entry(entries["META-INF/entitlement.json"])
            raw_signature = read_entry(entries["META-INF/signature.json"])
            try:
                manifest = yaml.safe_load(raw_yaml)
                file_manifest = json.loads(raw_files)
                entitlement = json.loads(raw_entitlement)
                signature = json.loads(raw_signature)
            except (UnicodeDecodeError, ValueError, yaml.YAMLError) as exc:
                raise PackageImportError("官方包清单格式无效") from exc
            if not isinstance(manifest, dict) or manifest.get("apiVersion") != BABEL_PACKAGE_API_VERSION or manifest.get("kind") != "Package":
                raise PackageImportError("官方包版本或类型不受支持")
            metadata = manifest.get("metadata")
            if not isinstance(metadata, dict) or not metadata.get("id") or not metadata.get("version"):
                raise PackageImportError("官方包缺少稳定 ID 或版本")
            entitlement_type = str(entitlement.get("entitlement_type") or "source")
            publisher = _safe_coordinate(metadata.get("publisher") or ("user" if entitlement_type == "source" else "babel-official"), "发布者")
            package_id = _safe_coordinate(metadata["id"], "ID")
            package_version = _safe_semver(metadata["version"], "版本")
            stable_coordinate = f"{publisher}/{package_id}"
            compatibility = manifest.get("compatibility") or {}
            if not isinstance(compatibility, dict):
                raise PackageImportError("官方包兼容性声明无效")
            self._check_compatibility(compatibility)
            if isinstance(file_manifest, dict):
                file_manifest = file_manifest.get("files")
            if not isinstance(file_manifest, list):
                raise PackageImportError("官方包 files.json 必须是数组或带 files 的对象")
            normalized_files: list[dict[str, Any]] = []
            for item in file_manifest:
                if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                    raise PackageImportError("官方包文件清单项无效")
                path = self._normalize_name(item["path"])
                if path in {"META-INF/files.json", "META-INF/signature.json"}:
                    raise PackageImportError("官方包文件清单不能自引用或包含签名文件")
                expected = {"path": path, "mediaType": str(item.get("mediaType") or "application/octet-stream"), "size": int(item.get("size", -1)), "sha256": str(item.get("sha256") or "")}
                info = entries.get(path)
                if info is None or info.file_size != expected["size"] or not expected["sha256"]:
                    raise PackageImportError(f"官方包文件清单缺失或大小不匹配：{path}")
                actual = _sha256(read_entry(info))
                if actual != expected["sha256"]:
                    raise PackageImportError(f"官方包文件摘要不匹配：{path}")
                normalized_files.append(expected)
            declared_paths = {item["path"] for item in normalized_files}
            actual_paths = set(entries) - {"META-INF/files.json", "META-INF/signature.json"}
            if declared_paths != actual_paths:
                raise PackageImportError("官方包存在未声明或缺失的文件")
            components = manifest.get("components") or []
            if not isinstance(components, list) or not components:
                raise PackageImportError("官方包至少需要一个组件")
            descriptors: list[dict[str, Any]] = []
            component_ids: set[str] = set()
            for component in components:
                if not isinstance(component, dict) or not component.get("id") or component.get("type") not in SUPPORTED_COMPONENT_TYPES:
                    raise PackageImportError("官方包组件声明无效")
                component_id = str(component["id"])
                if component_id in component_ids:
                    raise PackageImportError("官方包组件 ID 重复")
                component_ids.add(component_id)
                path = self._normalize_name(str(component.get("path") or ""))
                if path not in declared_paths and not any(name.startswith(path.rstrip("/") + "/") for name in declared_paths):
                    raise PackageImportError(f"组件入口不存在：{component_id}")
                component_version = _safe_semver(component.get("version") or package_version, f"组件版本：{component_id}")
                descriptors.append({**component, "id": component_id, "path": path, "version": component_version, "scope": str(component.get("scope") or "package")})
            dependencies: list[dict[str, Any]] = []
            graph: dict[str, list[str]] = {str(item["id"]): [] for item in descriptors}
            for component in descriptors:
                for dependency in component.get("dependsOn") or []:
                    if not isinstance(dependency, str) or ":" not in dependency:
                        raise PackageImportError(f"组件依赖格式无效：{component['id']}")
                    dependency_type, dependency_id = dependency.split(":", 1)
                    if dependency_id not in component_ids:
                        raise PackageImportError(f"组件依赖不存在：{dependency}")
                    target = next(item for item in descriptors if item["id"] == dependency_id)
                    if dependency_type != target["type"]:
                        raise PackageImportError(f"组件依赖类型不匹配：{dependency}")
                    graph[str(component["id"])].append(dependency_id)
                    dependencies.append({"component_id": str(component["id"]), "dependency_coordinate": f"{publisher}/{package_id}/{dependency_id}", "version_range": "", "scope": str(component.get("scope") or "package")})
            visiting: set[str] = set()
            visited: set[str] = set()
            def visit(node: str) -> None:
                if node in visiting:
                    raise PackageImportError("官方包组件依赖存在循环")
                if node in visited:
                    return
                visiting.add(node)
                for child in graph[node]:
                    visit(child)
                visiting.remove(node)
                visited.add(node)
            for component_id in graph:
                visit(component_id)
            entrypoints = manifest.get("entrypoints") or {}
            if not isinstance(entrypoints, dict):
                raise PackageImportError("官方包入口声明无效")
            for entrypoint in entrypoints.values():
                if isinstance(entrypoint, str) and ":" in entrypoint:
                    entry_id = entrypoint.split(":", 1)[1]
                    if entry_id not in component_ids:
                        raise PackageImportError(f"官方包入口组件不存在：{entrypoint}")
                    descriptor = next(item for item in descriptors if item["id"] == entry_id)
                    if descriptor.get("visibility", "public") != "public":
                        raise PackageImportError(f"官方包入口组件必须是 public：{entrypoint}")
            configuration = manifest.get("configuration") or []
            if not isinstance(configuration, list):
                raise PackageImportError("配置声明格式无效")
            normalized_configuration: list[dict[str, Any]] = []
            for declaration in configuration:
                if not isinstance(declaration, dict) or not declaration.get("namespace"):
                    raise PackageImportError("配置 Namespace 声明无效")
                item = dict(declaration)
                namespace = str(item["namespace"])
                schema_path = item.get("schema")
                if schema_path and not item.get("fields"):
                    normalized_schema_path = self._normalize_name(str(schema_path))
                    schema_info = entries.get(normalized_schema_path)
                    if schema_info is None:
                        raise PackageImportError(f"配置 Schema 不存在：{normalized_schema_path}")
                    try:
                        schema = json.loads(read_entry(schema_info))
                    except (UnicodeDecodeError, ValueError) as exc:
                        raise PackageImportError(f"配置 Schema 无效：{normalized_schema_path}") from exc
                    if isinstance(schema, dict) and isinstance(schema.get("fields"), list):
                        item["fields"] = schema["fields"]
                    elif isinstance(schema, dict) and isinstance(schema.get("properties"), dict):
                        required = set(schema.get("required") or [])
                        item["fields"] = [
                            {
                                "key": key,
                                "displayName": value.get("title") or key,
                                "description": value.get("description") or "",
                                "valueType": value.get("type") or "string",
                                "required": key in required,
                                "sensitive": bool(value.get("sensitive", False)),
                                "validation": {key: value[key] for key in ("minLength", "maxLength", "pattern") if key in value},
                            }
                            for key, value in schema["properties"].items()
                            if isinstance(value, dict)
                        ]
                    else:
                        raise PackageImportError(f"配置 Schema 必须声明 fields 或 properties：{normalized_schema_path}")
                documentation_url = item.get("documentation_url")
                if documentation_url and (not isinstance(documentation_url, str) or not documentation_url.startswith("https://")):
                    raise PackageImportError(f"配置文档地址必须是 HTTPS：{namespace}")
                normalized_configuration.append(item)
            protection = manifest.get("protection") or {}
            if not isinstance(protection, dict):
                raise PackageImportError("官方包保护声明无效")
            protection_mode = str(protection.get("mode") or "none")
            if protection_mode not in SUPPORTED_PROTECTION_MODES:
                raise PackageImportError("官方包保护模式不受支持")
            sealed_paths = tuple(self._normalize_name(str(item)) for item in (protection.get("sealedPaths") or []))
            if protection_mode == "sealed-trial" and not sealed_paths:
                raise PackageImportError("试用密封包缺少密封载荷清单")
            if protection_mode == "sealed-trial" and any(path not in declared_paths for path in sealed_paths):
                raise PackageImportError("试用密封载荷不在文件清单中")
            if entitlement_type not in {"lead", "single", "member", "source", "permanent"}:
                raise PackageImportError("官方权益类型无效")
            if entitlement.get("package_id") and str(entitlement["package_id"]) != package_id:
                raise PackageImportError("官方权益与包 ID 不一致")
            if entitlement.get("version") and str(entitlement["version"]) != package_version:
                raise PackageImportError("官方权益与包版本不一致")
            if entitlement_type in {"lead", "single", "member"}:
                self._verify_signature(raw_yaml, normalized_files, entitlement, signature, trusted_keys or self._trusted_keys())
            elif signature.get("status") not in {"source-only", None}:
                self._verify_signature(raw_yaml, normalized_files, entitlement, signature, trusted_keys or self._trusted_keys())
            return ParsedPackage(
                archive_digest=_sha256(payload), publisher=publisher, package_id=package_id,
                stable_coordinate=stable_coordinate, version=package_version,
                manifest=manifest, entitlement=entitlement, signature=signature,
                files=tuple(normalized_files), component_descriptors=tuple(descriptors),
                configuration=tuple(normalized_configuration), dependencies=tuple(dependencies), entrypoints=entrypoints,
                compatibility=compatibility, protection_mode=protection_mode, sealed_paths=sealed_paths,
                signature_key_id=str(signature.get("signing_key_id") or ""),
                valid_from=_parse_time(entitlement.get("valid_from") or (manifest.get("executionPolicy") or {}).get("validFrom")),
                expires_at=_parse_time(entitlement.get("expires_at") or (manifest.get("executionPolicy") or {}).get("expiresAt")),
            )

    def install_bytes(self, payload: bytes, account_id, *, trusted_keys: dict[str, bytes] | None = None, recovery_token: str | None = None) -> dict[str, Any]:
        parsed = self.parse_bytes(payload, trusted_keys=trusted_keys)
        if parsed.protection_mode == "sealed-trial" or parsed.entitlement.get("installation_signing_public_key_sha256"):
            self._identity.validate_entitlement(parsed.entitlement)
        package_root = Path(current_app.config.get("BABEL_AGENT_OS_PACKAGE_ROOT") or Path(current_app.config["BABEL_AGENT_OS_LOCAL_DATA_DIR"]) / "packages").resolve()
        package_root.mkdir(parents=True, exist_ok=True)
        existing = self.db.session.query(InstalledPackage).filter(
            InstalledPackage.account_id == account_id,
            InstalledPackage.package_id == parsed.package_id,
            InstalledPackage.version == parsed.version,
        ).one_or_none()
        if existing is not None:
            if existing.digest != parsed.archive_digest:
                raise PackageImportError("同一包版本的内容摘要不一致，拒绝覆盖")
            return self.dump_installed(existing)
        latest = self.db.session.query(InstalledPackage).filter(
            InstalledPackage.account_id == account_id,
            InstalledPackage.package_id == parsed.package_id,
            InstalledPackage.state.in_(["installed", "expired"]),
        ).order_by(desc(InstalledPackage.created_at)).first()
        if latest is not None and _version_key(parsed.version) < _version_key(latest.version):
            raise PackageImportError("不能安装低于当前版本的官方包")
        # Keep installations account-scoped. The same package coordinate can
        # legitimately be issued to two local accounts with different
        # entitlements, so a global path would let one install overwrite the
        # other account's archive.
        account_root = package_root / str(account_id)
        package_dir = account_root / parsed.package_id / parsed.version
        staging_dir = account_root / ".staging" / f"{parsed.package_id}-{parsed.archive_digest}"
        archive_path = account_root / f"{parsed.package_id}-{parsed.version}.babelpkg"
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
        job = PackageInstallJob(
            account_id=account_id,
            package_id=parsed.package_id,
            version=parsed.version,
            digest=parsed.archive_digest,
            status="processing",
            stage="downloading",
            recovery_token_hash=_sha256(recovery_token.encode("utf-8")) if recovery_token else None,
            job_metadata={"publisher": parsed.publisher, "stable_coordinate": parsed.stable_coordinate},
        )
        self.db.session.add(job)
        self.db.session.flush()
        try:
            staging_dir.mkdir(parents=True, exist_ok=False)
            job.stage = "staged"
            import io

            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    relative = Path(self._normalize_name(info.filename))
                    target = (staging_dir / relative).resolve()
                    if staging_dir not in target.parents:
                        raise PackageImportError("官方包文件路径越界")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info) as source, target.open("wb") as destination:
                        shutil.copyfileobj(source, destination, length=1024 * 1024)
            job.stage = "verified"
            job.status = "processing"
            package_dir.parent.mkdir(parents=True, exist_ok=True)
            if package_dir.exists():
                shutil.rmtree(package_dir)
            os.replace(staging_dir, package_dir)
            temporary_archive = archive_path.with_suffix(archive_path.suffix + ".tmp")
            temporary_archive.write_bytes(payload)
            os.replace(temporary_archive, archive_path)
            job.stage = "planned"
            with self.db.auto_commit():
                if latest is not None:
                    latest.state = "superseded"
                needs_configuration = any(
                    isinstance(field, dict) and bool(field.get("required")) and field.get("defaultValue") in (None, "", {})
                    for declaration in parsed.configuration
                    for field in (declaration.get("fields") or [])
                )
                install_state = "needs_configuration" if needs_configuration else "installed"
                installed = InstalledPackage(
                    account_id=account_id, publisher=parsed.publisher, package_id=parsed.package_id,
                    stable_coordinate=parsed.stable_coordinate, version=parsed.version,
                    digest=parsed.archive_digest, package_path=str(package_dir), state=install_state,
                    install_status=install_state,
                    entitlement_type=str(parsed.entitlement.get("entitlement_type") or "permanent"), claim_id=str(parsed.entitlement.get("claim_id") or ""),
                    signature_status="signed" if parsed.signature.get("status") != "source-only" else "source-only",
                    protection_mode=parsed.protection_mode,
                    valid_from=parsed.valid_from.replace(tzinfo=None) if parsed.valid_from else None,
                    expires_at=parsed.expires_at.replace(tzinfo=None) if parsed.expires_at else None,
                    entrypoints=parsed.entrypoints, compatibility=parsed.compatibility,
                    export_policy="restricted" if parsed.entitlement.get("entitlement_type") != "source" else "allowed",
                    installation_signing_key_hash=str(parsed.entitlement.get("installation_signing_public_key_sha256") or "") or None,
                    installation_encryption_key_hash=str(parsed.entitlement.get("installation_encryption_public_key_sha256") or "") or None,
                    source="user" if str(parsed.entitlement.get("entitlement_type") or "") == "source" else "official",
                    manifest={"babel": parsed.manifest, "configuration": list(parsed.configuration), "entitlement": parsed.entitlement, "signature": parsed.signature},
                )
                self.db.session.add(installed)
                self.db.session.flush()
                job.stage = "installing"
                for descriptor in parsed.component_descriptors:
                    descriptor_path = str(descriptor["path"])
                    matching = [item for item in parsed.files if item["path"] == descriptor_path or item["path"].startswith(descriptor_path.rstrip("/") + "/")]
                    digest = _sha256(_canonical_json(matching))
                    component_record = InstalledPackageComponent(
                        package_install_id=installed.id, publisher=parsed.publisher, component_id=descriptor["id"],
                        stable_coordinate=f"{parsed.stable_coordinate}/{descriptor['id']}", component_type=descriptor["type"],
                        component_version=str(descriptor.get("version") or parsed.version), entry_path=descriptor_path,
                        visibility=str(descriptor.get("visibility") or "public"), scope=str(descriptor.get("scope") or "package"),
                        content_digest=digest,
                        component_metadata=descriptor,
                    )
                    self.db.session.add(component_record)
                    self.db.session.flush()
                    projection_type = str(descriptor["type"])
                    projection_id = f"official:{installed.id}:{descriptor['id']}"
                    if projection_type in {"tool", "mcp", "cli"}:
                        source_type = "mcp" if projection_type == "mcp" else "cli" if projection_type == "cli" else "api"
                        provider = ToolProvider(
                            account_id=account_id,
                            source_type=source_type,
                            name=f"{parsed.stable_coordinate}/{descriptor['id']}",
                            description=str(descriptor.get("description") or "官方包组件"),
                            status="active" if install_state == "installed" else "disabled",
                            transport=str(descriptor.get("transport") or "http"),
                            url=str(descriptor.get("url") or ""),
                            config={"official_package_install_id": str(installed.id), "official_component_id": str(descriptor["id"]), "manifest": descriptor},
                        )
                        self.db.session.add(provider)
                        self.db.session.flush()
                        tool = Tool(
                            account_id=account_id,
                            provider_id=provider.id,
                            source_type=source_type,
                            tool_key=str(descriptor.get("toolKey") or descriptor["id"]),
                            name=str(descriptor.get("name") or descriptor["id"]),
                            description=str(descriptor.get("description") or "官方包组件"),
                            status="active" if install_state == "installed" else "disabled",
                            enabled=install_state == "installed",
                            url=str(descriptor.get("url") or ""),
                            method=str(descriptor.get("method") or "POST"),
                            parameters=descriptor.get("parameters") if isinstance(descriptor.get("parameters"), list) else [],
                            input_schema=descriptor.get("inputSchema") if isinstance(descriptor.get("inputSchema"), dict) else {},
                            tool_metadata=descriptor,
                        )
                        self.db.session.add(tool)
                        self.db.session.flush()
                        projection_type = "tool_provider"
                        projection_id = str(provider.id)
                        component_record.projection_type = projection_type
                        component_record.projection_id = projection_id
                    self.db.session.add(PackageProjectionBinding(
                        package_install_id=installed.id,
                        component_id=str(descriptor["id"]),
                        projection_type=projection_type,
                        projection_id=projection_id,
                        state="active" if install_state == "installed" else "needs_configuration",
                        read_only=True,
                        binding_metadata={"publisher": parsed.publisher, "stable_coordinate": f"{parsed.stable_coordinate}/{descriptor['id']}"},
                    ))
                for dependency in parsed.dependencies:
                    self.db.session.add(InstalledPackageDependency(package_install_id=installed.id, **dependency))
                self._upsert_configuration_templates(parsed.configuration)
                job.status = install_state
                job.stage = install_state
                job.job_metadata = {"installed_package_id": str(installed.id), "publisher": parsed.publisher, "stable_coordinate": parsed.stable_coordinate}
            return self.dump_installed(installed)
        except Exception:
            try:
                self.db.session.rollback()
                job.status = "failed"
                job.stage = "rolling_back"
                job.error_code = "INSTALL_FAILED"
                job.error_message = "官方包安装失败"
                self.db.session.add(job)
                self.db.session.commit()
            except Exception:
                self.db.session.rollback()
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            if package_dir.exists() and not self.db.session.query(InstalledPackage).filter(InstalledPackage.package_path == str(package_dir)).first():
                shutil.rmtree(package_dir, ignore_errors=True)
            if archive_path.exists() and not self.db.session.query(InstalledPackage).filter(InstalledPackage.package_path == str(package_dir)).first():
                archive_path.unlink(missing_ok=True)
            raise

    def _loaded_archive(self, installed: InstalledPackage, *, trusted_keys: dict[str, bytes] | None = None) -> tuple[ParsedPackage, zipfile.ZipFile, Any, InstallationIdentity | None]:
        package_path = Path(installed.package_path)
        if not package_path.is_dir():
            raise PackageImportError("官方包安装目录不存在")
        archive_path = package_path.parent / f"{installed.package_id}-{installed.version}.babelpkg"
        if not archive_path.is_file():
            raise PackageImportError("官方包归档文件不存在")
        import io
        archive = zipfile.ZipFile(io.BytesIO(archive_path.read_bytes()))
        try:
            parsed = self.parse_bytes(archive_path.read_bytes(), trusted_keys=trusted_keys)
            if parsed.archive_digest != installed.digest or parsed.publisher != installed.publisher or parsed.package_id != installed.package_id or parsed.version != installed.version:
                raise PackageImportError("官方包本地完整性校验失败")
            identity = self._identity.validate_entitlement(parsed.entitlement) if parsed.protection_mode == "sealed-trial" or parsed.entitlement.get("installation_signing_public_key_sha256") else None
            return parsed, archive, package_path, identity
        except Exception:
            archive.close()
            raise

    def _upsert_configuration_templates(self, declarations: Iterable[dict[str, Any]]) -> None:
        for declaration in declarations:
            if not isinstance(declaration, dict) or not declaration.get("namespace"):
                raise PackageImportError("配置 Namespace 声明无效")
            namespace = str(declaration["namespace"])
            template = self.db.session.query(ConfigurationTemplate).filter(
                ConfigurationTemplate.namespace == namespace,
                ConfigurationTemplate.version == int(declaration.get("version") or 1),
            ).one_or_none()
            if template is None:
                template = ConfigurationTemplate(
                    namespace=namespace, version=int(declaration.get("version") or 1),
                    display_name=str(declaration.get("displayName") or namespace),
                    description=str(declaration.get("description") or ""),
                    documentation_url=str(declaration.get("documentation_url") or ""),
                    owner_type="official_package", owner_key=namespace,
                )
                self.db.session.add(template)
                self.db.session.flush()
            elif declaration.get("documentation_url"):
                template.documentation_url = str(declaration["documentation_url"])
            schema = declaration.get("fields") or []
            if not isinstance(schema, list):
                raise PackageImportError(f"配置 Schema 无效：{namespace}")
            for index, field in enumerate(schema):
                if not isinstance(field, dict) or not field.get("key"):
                    raise PackageImportError(f"配置字段无效：{namespace}")
                row = self.db.session.query(ConfigurationFieldDefinition).filter(
                    ConfigurationFieldDefinition.template_id == template.id,
                    ConfigurationFieldDefinition.field_key == str(field["key"]),
                ).one_or_none()
                values = dict(
                    display_name=str(field.get("displayName") or field["key"]), description=str(field.get("description") or ""),
                    value_type=str(field.get("valueType") or "string"), input_type=str(field.get("inputType") or "text"),
                    required=bool(field.get("required", False)), sensitive=bool(field.get("sensitive", False)),
                    default_value=field.get("defaultValue") if isinstance(field.get("defaultValue"), dict) else {"value": field.get("defaultValue", "")},
                    validation=field.get("validation") if isinstance(field.get("validation"), dict) else {},
                    placeholder=str(field.get("placeholder") or ""), sort_order=index,
                )
                if row is None:
                    self.db.session.add(ConfigurationFieldDefinition(template_id=template.id, field_key=str(field["key"]), **values))
                else:
                    for key, value in values.items():
                        setattr(row, key, value)

    def _configuration_complete(self, account_id, declarations: Iterable[dict[str, Any]]) -> bool:
        for declaration in declarations:
            namespace = str(declaration.get("namespace") or "")
            version = int(declaration.get("version") or 1)
            template = self.db.session.query(ConfigurationTemplate).filter(
                ConfigurationTemplate.namespace == namespace,
                ConfigurationTemplate.version == version,
            ).one_or_none()
            if template is None:
                return False
            required_fields = [field for field in (declaration.get("fields") or []) if isinstance(field, dict) and field.get("required")]
            if not required_fields:
                continue
            profiles = self.db.session.query(UserConfigurationProfile).filter(
                UserConfigurationProfile.account_id == account_id,
                UserConfigurationProfile.template_id == template.id,
                UserConfigurationProfile.enabled.is_(True),
            ).all()
            values = self.db.session.query(UserConfigurationValue).filter(
                UserConfigurationValue.account_id == account_id,
                UserConfigurationValue.profile_id.in_([profile.id for profile in profiles]),
            ).all() if profiles else []
            values_by_key = {row.field_key: row for row in values}
            for field in required_fields:
                row = values_by_key.get(str(field.get("key")))
                raw_value = row.value.get("value") if row is not None and isinstance(row.value, dict) and "value" in row.value else row.value if row is not None else None
                if row is None or (not row.encrypted_value and raw_value in (None, "", {}, [])):
                    return False
        return True

    def assert_can_execute(self, package_install_id, account_id, *, trusted_keys: dict[str, bytes] | None = None) -> dict[str, Any]:
        installed = self.db.session.query(InstalledPackage).filter(
            InstalledPackage.id == package_install_id,
            InstalledPackage.account_id == account_id,
        ).one_or_none()
        if installed is None:
            raise NotFoundException("官方包不存在")
        if installed.state == "needs_configuration":
            parsed_configuration = (installed.manifest or {}).get("babel", {}).get("configuration") or []
            if not self._configuration_complete(account_id, parsed_configuration):
                raise ForbiddenException("官方包仍缺少必填配置")
            installed.state = "installed"
            installed.install_status = "installed"
            self.db.session.query(InstalledPackageComponent).filter(
                InstalledPackageComponent.package_install_id == installed.id,
            ).update({InstalledPackageComponent.state: "installed"}, synchronize_session=False)
            bindings = self.db.session.query(PackageProjectionBinding).filter(
                PackageProjectionBinding.package_install_id == installed.id,
            ).all()
            for binding in bindings:
                binding.state = "active"
            for provider in self.db.session.query(ToolProvider).filter(ToolProvider.account_id == account_id).all():
                config = provider.config if isinstance(provider.config, dict) else {}
                if str(config.get("official_package_install_id") or "") != str(installed.id):
                    continue
                provider.status = "active"
                for tool in provider.tools:
                    tool.status = "active"
                    tool.enabled = True
            self.db.session.commit()
        if installed.state not in {"installed", "expired"}:
            raise ForbiddenException("官方包当前不可执行")
        parsed, archive, _, _ = self._loaded_archive(installed, trusted_keys=trusted_keys)
        archive.close()
        if parsed.valid_from and datetime.now(timezone.utc) < parsed.valid_from:
            raise ForbiddenException("官方包尚未到生效时间")
        signed_expires = parsed.expires_at.replace(tzinfo=None) if parsed.expires_at else None
        if installed.expires_at != signed_expires or installed.protection_mode != parsed.protection_mode or installed.entitlement_type != str(parsed.entitlement.get("entitlement_type") or "permanent"):
            raise PackageImportError("官方包本地权益投影与签名声明不一致")
        if parsed.expires_at and datetime.now(timezone.utc) >= parsed.expires_at:
            if installed.state != "expired":
                installed.state = "expired"
                installed.install_status = "expired"
                self.db.session.commit()
            raise ForbiddenException("官方包已过期")
        if installed.state == "expired":
            raise PackageImportError("官方包过期状态与签名声明不一致")
        return self.dump_installed(installed)

    @contextmanager
    def execution_scope(self, package_install_id, account_id, *, trusted_keys: dict[str, bytes] | None = None):
        """Yield a safe package root for one execution.

        Permanent packages are exposed read-only from their atomically
        installed directory. Trial packages are copied into a Babel-owned
        temporary directory and only their declared sealed files are
        decrypted there. The temporary directory is removed on every exit.
        """
        installed = self.db.session.query(InstalledPackage).filter(
            InstalledPackage.id == package_install_id,
            InstalledPackage.account_id == account_id,
        ).one_or_none()
        if installed is None:
            raise NotFoundException("官方包不存在")
        self.assert_can_execute(package_install_id, account_id, trusted_keys=trusted_keys)
        parsed, archive, package_path, identity = self._loaded_archive(installed, trusted_keys=trusted_keys)
        archive.close()
        if parsed.protection_mode != "sealed-trial":
            yield package_path
            return
        runtime_root = Path(current_app.config.get("BABEL_AGENT_OS_RUNTIME_ROOT") or Path(current_app.config["BABEL_AGENT_OS_LOCAL_DATA_DIR"]) / "runtime") / str(installed.id)
        runtime_root.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix="execution-", dir=str(runtime_root)))
        try:
            shutil.copytree(package_path, temporary, dirs_exist_ok=True)
            assert identity is not None
            for sealed_path in parsed.sealed_paths:
                target = temporary / sealed_path
                if not target.is_file():
                    raise PackageImportError("官方试用密封文件不存在")
                plaintext = self._identity.decrypt_jwe(target.read_text(encoding="utf-8"), identity)
                target.write_bytes(plaintext)
            yield temporary
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
            try:
                if runtime_root.exists() and not any(runtime_root.iterdir()):
                    runtime_root.rmdir()
            except OSError:
                pass

    @staticmethod
    def _zip_from_directory(package_path: Path) -> bytes:
        import io

        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(item for item in package_path.rglob("*") if item.is_file()):
                archive.write(path, path.relative_to(package_path).as_posix())
        return output.getvalue()

    @staticmethod
    def dump_installed(installed: InstalledPackage) -> dict[str, Any]:
        return {
            "id": str(installed.id), "publisher": installed.publisher, "package_id": installed.package_id,
            "stable_coordinate": installed.stable_coordinate, "version": installed.version,
            "digest": installed.digest, "state": installed.state, "install_status": installed.install_status,
            "entitlement_type": installed.entitlement_type, "protection_mode": installed.protection_mode,
            "claim_id": installed.claim_id, "expires_at": installed.expires_at.isoformat() if installed.expires_at else None,
            "valid_from": installed.valid_from.isoformat() if installed.valid_from else None,
            "entrypoints": installed.entrypoints or {}, "compatibility": installed.compatibility or {},
            "export_policy": installed.export_policy, "path": installed.package_path,
        }

    def list_installed(self, account_id) -> list[dict[str, Any]]:
        rows = self.db.session.query(InstalledPackage).filter(InstalledPackage.account_id == account_id).order_by(desc(InstalledPackage.updated_at)).all()
        return [self.dump_installed(row) for row in rows]

    def list_components(self, package_install_id, account_id) -> list[dict[str, Any]]:
        installed = self.db.session.query(InstalledPackage).filter(
            InstalledPackage.id == package_install_id,
            InstalledPackage.account_id == account_id,
        ).one_or_none()
        if installed is None:
            raise NotFoundException("官方包不存在")
        rows = self.db.session.query(InstalledPackageComponent).filter(
            InstalledPackageComponent.package_install_id == installed.id,
        ).order_by(InstalledPackageComponent.component_id).all()
        return [{
            "id": str(row.id), "component_id": row.component_id, "publisher": row.publisher,
            "stable_coordinate": row.stable_coordinate, "component_type": row.component_type,
            "version": row.component_version, "entry_path": row.entry_path,
            "projection_type": row.projection_type, "projection_id": row.projection_id,
            "state": row.state, "metadata": row.component_metadata or {},
        } for row in rows]
