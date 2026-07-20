#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Local-first CLI manifests, workspace policy and guarded execution.

This module intentionally starts processes with ``shell=False`` and treats a
CLI manifest as data.  It is a permission gate, not a sandbox: a third-party
executable can still do work internally that cannot be observed by the host.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

from internal.exception import ValidateErrorException


POLICY_FILENAME = "cli-policy.dat"
POLICY_VERSION = 1
SUPPORTED_EFFECTS = {"read", "write", "destructive"}
SUPPORTED_AUTHORIZATIONS = {"once", "exact", "operation"}
SUPPORTED_MODES = {"workspace_only", "selected_roots", "global"}
_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_RISK_RULES = (
    ("recursive_delete", re.compile(r"(?i)(rm\s+-rf|shutil\.rmtree|remove-item\s+.*-recurse)"), "high", "递归删除"),
    ("remote_shell", re.compile(r"(?i)(curl|wget).{0,160}\|\s*(sh|bash|powershell)"), "high", "远程脚本直接执行"),
    ("dynamic_exec", re.compile(r"(?i)(subprocess|os\.system|child_process|eval\s*\()"), "medium", "动态进程或代码执行"),
    ("credential_access", re.compile(r"(?i)(api[_-]?key|token|secret|password|authorization)"), "medium", "凭据访问"),
    ("network_access", re.compile(r"(?i)(https?://|socket|requests\.|urllib)"), "low", "网络访问"),
)


class CLIValidationError(ValidateErrorException):
    """Manifest or invocation cannot be represented safely."""


class CLIAuthorizationRequired(ValidateErrorException):
    """The invocation is valid but needs a user authorization decision."""


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _config_secret() -> str:
    source = os.getenv("BABEL_AGENT_OS_CONFIG_ENCRYPTION_KEY") or os.getenv("JWT_SECRET_KEY")
    if not source:
        raise CLIValidationError("未配置加密秘密，无法保存 CLI 权限策略")
    return source


def _policy_key(account_id: UUID | str) -> bytes:
    # UUID is only an account namespace.  Confidentiality comes from the
    # existing application secret; no database key or predictable MD5 key is
    # persisted.
    message = f"babel-agent-os/cli-policy/v1/{account_id}".encode("utf-8")
    digest = hmac.new(_config_secret().encode("utf-8"), message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest)


def workspace_root(chat_service_id: UUID | str) -> Path:
    configured = current_app.config.get("BABEL_AGENT_OS_LOCAL_FILES_DIR") or os.getenv(
        "BABEL_AGENT_OS_LOCAL_FILES_DIR", "./storage/local/files"
    )
    root = (Path(configured).expanduser().resolve() / "chat-services" / str(chat_service_id)).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink() or not root.is_dir():
        raise CLIValidationError("对话服务工作区不是安全目录")
    return root


def choose_local_directories() -> list[str]:
    """Open the local multi-folder chooser and return resolved absolute paths.

    A browser file input deliberately withholds absolute local paths, while the
    CLI policy must persist paths the backend can enforce.  This endpoint is
    therefore intentionally local-desktop only.
    """
    if sys.platform != "darwin":
        raise CLIValidationError("当前运行环境不支持系统目录选择，请在本机桌面环境中打开 Babel Agent OS")

    script = """
set selectedFolders to choose folder with prompt "选择允许 CLI 访问的文件夹（可多选）" with multiple selections allowed
set resultPaths to {}
repeat with selectedFolder in selectedFolders
    set end of resultPaths to POSIX path of selectedFolder
end repeat
set AppleScript's text item delimiters to linefeed
return resultPaths as text
"""
    try:
        completed = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CLIValidationError("无法打开系统目录选择器") from exc

    if completed.returncode:
        # macOS reports error -128 when the user cancels the picker.  Cancel is
        # an ordinary no-op, rather than a policy-update failure.
        if "-128" in (completed.stderr or ""):
            return []
        raise CLIValidationError(f"系统目录选择器打开失败: {(completed.stderr or '').strip()}")

    roots: list[str] = []
    for item in completed.stdout.splitlines():
        raw_path = item.strip()
        if not raw_path:
            continue
        path = Path(raw_path).expanduser().resolve()
        if not path.is_dir():
            raise CLIValidationError(f"所选路径不是目录: {path}")
        if str(path) not in roots:
            roots.append(str(path))
    return roots


def normalize_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        raise CLIValidationError("CLI Manifest 必须是对象")
    executable = str(manifest.get("executable") or "").strip()
    if not executable or "/" in executable or "\\" in executable:
        # Absolute executable paths are allowed only when they are explicitly
        # configured, but shell/path separators in a bare manifest are not.
        if not Path(executable).is_absolute():
            raise CLIValidationError("CLI executable 必须是可执行文件名或绝对路径")
    operations = manifest.get("operations")
    if not isinstance(operations, list) or not operations:
        raise CLIValidationError("CLI Manifest 至少需要一个 operation")
    normalized_ops: list[dict[str, Any]] = []
    names: set[str] = set()
    for raw in operations:
        if not isinstance(raw, dict):
            raise CLIValidationError("CLI operation 必须是对象")
        name = str(raw.get("name") or "").strip()
        if not name or name in names:
            raise CLIValidationError("CLI operation 名称不能为空且不能重复")
        argv = raw.get("argv", [])
        if not isinstance(argv, list) or not all(isinstance(item, str) for item in argv):
            raise CLIValidationError(f"CLI operation {name} 的 argv 必须是字符串数组")
        args_schema = raw.get("args_schema") or {}
        if not isinstance(args_schema, dict):
            raise CLIValidationError(f"CLI operation {name} 的 args_schema 必须是对象")
        effect = str(raw.get("effect") or "read").strip().lower()
        if effect not in SUPPORTED_EFFECTS:
            raise CLIValidationError(f"CLI operation {name} 的 effect 不受支持")
        path_args = raw.get("path_args") or []
        if not isinstance(path_args, list) or not all(isinstance(item, str) for item in path_args):
            raise CLIValidationError(f"CLI operation {name} 的 path_args 必须是字符串数组")
        placeholders = {item for token in argv for item in _PLACEHOLDER.findall(token)}
        unknown_paths = set(path_args) - placeholders
        if unknown_paths:
            raise CLIValidationError(f"CLI operation {name} 的 path_args 未出现在 argv: {sorted(unknown_paths)}")
        names.add(name)
        normalized_ops.append({
            "name": name,
            "description": str(raw.get("description") or ""),
            "argv": argv,
            "args_schema": args_schema,
            "effect": effect,
            "path_args": path_args,
        })
    return {
        "version": int(manifest.get("version") or 1),
        "executable": executable,
        "operations": normalized_ops,
        "risk_notes": str(manifest.get("risk_notes") or ""),
    }


def scan_manifest(manifest: dict[str, Any]) -> list[dict[str, str]]:
    text = _json(manifest)
    risks: list[dict[str, str]] = []
    for code, pattern, severity, label in _RISK_RULES:
        match = pattern.search(text)
        if match:
            risks.append({"code": code, "severity": severity, "label": label, "location": f"manifest:{match.start()}"})
    return risks


def discover_clis(names: Iterable[str] | None = None) -> list[dict[str, Any]]:
    candidates = list(names or ("rg", "pandoc", "gh", "git", "python", "python3", "node", "npm", "grep", "find"))
    result = []
    seen: set[str] = set()
    for name in candidates:
        path = shutil.which(name)
        if not path or path in seen:
            continue
        seen.add(path)
        version = ""
        try:
            completed = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=3, check=False)
            version = (completed.stdout or completed.stderr).splitlines()[0][:255] if (completed.stdout or completed.stderr) else ""
        except (OSError, subprocess.TimeoutExpired):
            pass
        result.append({"name": name, "path": path, "version": version})
    return result


def _resolve_path(value: str | Path, base: Path) -> Path:
    path = Path(str(value)).expanduser()
    if not path.is_absolute():
        path = base / path
    return path.resolve(strict=False)


def _within(path: Path, roots: list[Path]) -> bool:
    return any(path == root or root in path.parents for root in roots)


@dataclass
class CLIPolicyStore:
    account_id: UUID | str
    chat_service_id: UUID | str

    @property
    def path(self) -> Path:
        return workspace_root(self.chat_service_id) / POLICY_FILENAME

    def _default(self) -> dict[str, Any]:
        return {"version": POLICY_VERSION, "chat_service_id": str(self.chat_service_id), "mode": "workspace_only", "selected_roots": [], "grants": []}

    def load(self) -> dict[str, Any]:
        path = self.path
        if not path.exists():
            return self._default()
        try:
            payload = Fernet(_policy_key(self.account_id)).decrypt(path.read_bytes())
            data = json.loads(payload.decode("utf-8"))
            if data.get("version") != POLICY_VERSION or str(data.get("chat_service_id")) != str(self.chat_service_id):
                raise ValueError("policy identity mismatch")
            data.setdefault("selected_roots", [])
            data.setdefault("grants", [])
            return data
        except (InvalidToken, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise CLIValidationError("CLI 权限策略无法解密或已损坏，请在设置中重置") from exc

    def save(self, data: dict[str, Any]) -> dict[str, Any]:
        normalized = self._default() | data
        normalized["version"] = POLICY_VERSION
        normalized["chat_service_id"] = str(self.chat_service_id)
        normalized["selected_roots"] = [str(_resolve_path(item, workspace_root(self.chat_service_id))) for item in normalized.get("selected_roots", [])]
        blob = Fernet(_policy_key(self.account_id)).encrypt(_json(normalized).encode("utf-8"))
        path = self.path
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=".cli-policy-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as temp:
                temp.write(blob)
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp_name, path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
        return normalized

    def reset(self) -> dict[str, Any]:
        return self.save(self._default())

    def public(self) -> dict[str, Any]:
        data = self.load()
        return {"version": data["version"], "chat_service_id": data["chat_service_id"], "mode": data.get("mode", "workspace_only"), "selected_roots": data.get("selected_roots", []), "grants": data.get("grants", [])}


class CLIRuntime:
    """Manifest execution and per-chat-service authorization gate."""

    def policy(self, account_id: UUID | str, chat_service_id: UUID | str) -> CLIPolicyStore:
        return CLIPolicyStore(account_id, chat_service_id)

    @staticmethod
    def _append_audit(chat_service_id: UUID | str, record: dict[str, Any]) -> None:
        """Keep a bounded, local, redacted execution trail separate from policy."""
        path = workspace_root(chat_service_id) / "cli-audit.log"
        safe = {
            "timestamp": int(time.time()),
            "provider_id": str(record.get("provider_id") or ""),
            "operation": str(record.get("operation") or ""),
            "effect": str(record.get("effect") or ""),
            "returncode": record.get("returncode"),
            "duration_ms": record.get("duration_ms"),
        }
        with path.open("a", encoding="utf-8") as handle:
            handle.write(_json(safe) + "\n")
        lines = path.read_text(encoding="utf-8").splitlines()[-200:]
        path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    def update_policy(self, account_id: UUID | str, chat_service_id: UUID | str, payload: dict[str, Any]) -> dict[str, Any]:
        store = self.policy(account_id, chat_service_id)
        data = store.load()
        if payload.get("reset"):
            return store.reset()
        mode = str(payload.get("mode", data.get("mode", "workspace_only")))
        if mode not in SUPPORTED_MODES:
            raise CLIValidationError("CLI 权限范围只支持 workspace_only、selected_roots、global")
        roots = payload.get("selected_roots", data.get("selected_roots", []))
        if not isinstance(roots, list) or not all(isinstance(item, str) and item.strip() for item in roots):
            raise CLIValidationError("selected_roots 必须是目录字符串数组")
        if mode == "selected_roots":
            roots = [str(_resolve_path(item, workspace_root(chat_service_id))) for item in roots]
        else:
            roots = []
        grants = payload.get("grants", data.get("grants", []))
        if not isinstance(grants, list):
            raise CLIValidationError("grants 必须是数组")
        return store.save({"mode": mode, "selected_roots": roots, "grants": grants})

    def _roots(self, policy: dict[str, Any], chat_service_id: UUID | str) -> list[Path]:
        workspace = workspace_root(chat_service_id)
        mode = policy.get("mode", "workspace_only")
        if mode == "global":
            return []
        roots = [workspace]
        if mode == "selected_roots":
            roots.extend(_resolve_path(item, workspace) for item in policy.get("selected_roots", []))
        return roots

    def _authorization(self, policy: dict[str, Any], *, provider_id: str, operation: dict[str, Any], argv: list[str], paths: list[Path], effect: str) -> bool:
        roots = self._roots(policy, policy["chat_service_id"])
        if effect == "read" and (not roots or all(_within(path, roots) for path in paths)):
            return True
        digest = hashlib.sha256(_json(argv).encode("utf-8")).hexdigest()
        for grant in policy.get("grants", []):
            if grant.get("provider_id") != provider_id or grant.get("effect") != effect:
                continue
            if grant.get("scope") == "exact" and grant.get("command_hash") != digest:
                continue
            if grant.get("scope") == "operation" and grant.get("operation") != operation.get("name"):
                continue
            grant_roots = [Path(item) for item in grant.get("roots", [])]
            if grant_roots and not all(_within(path, grant_roots) for path in paths):
                continue
            return True
        return False

    def run(self, *, account_id: UUID | str, chat_service_id: UUID | str, provider_id: str, provider_config: dict[str, Any], operation: dict[str, Any], args: dict[str, Any] | None = None, cwd: str | None = None, authorization: str | None = None) -> dict[str, Any]:
        manifest = normalize_manifest({"executable": provider_config.get("executable"), "operations": provider_config.get("manifest", {}).get("operations", [])})
        operation_name = str(operation.get("name") or "")
        if operation_name not in {item["name"] for item in manifest["operations"]}:
            raise CLIValidationError("CLI operation 不存在")
        operation = next(item for item in manifest["operations"] if item["name"] == operation_name)
        values = args or {}
        argv: list[str] = []
        for token in operation["argv"]:
            argv.append(_PLACEHOLDER.sub(lambda match: str(values.get(match.group(1), "")), token))
        workspace = workspace_root(chat_service_id)
        working_dir = _resolve_path(cwd or workspace, workspace)
        if not working_dir.is_dir():
            raise CLIValidationError("CLI cwd 必须是存在的目录")
        paths = [_resolve_path(str(values[name]), working_dir) for name in operation.get("path_args", []) if values.get(name)]
        policy_store = self.policy(account_id, chat_service_id)
        policy = policy_store.load()
        roots = self._roots(policy, chat_service_id)
        if roots and (not _within(working_dir, roots) or any(not _within(path, roots) for path in paths)):
            if authorization not in SUPPORTED_AUTHORIZATIONS:
                raise CLIAuthorizationRequired("该 CLI 请求访问对话服务工作区之外的目录，需要用户授权", data={"authorization_required": True, "options": sorted(SUPPORTED_AUTHORIZATIONS), "cwd": str(working_dir), "paths": [str(item) for item in paths], "effect": operation["effect"]})
        if not self._authorization(policy, provider_id=provider_id, operation=operation, argv=argv, paths=paths, effect=operation["effect"]):
            if operation["effect"] != "read" and authorization not in SUPPORTED_AUTHORIZATIONS:
                raise CLIAuthorizationRequired("该 CLI 操作会修改文件或产生破坏性影响，需要用户授权", data={"authorization_required": True, "options": sorted(SUPPORTED_AUTHORIZATIONS), "effect": operation["effect"], "operation": operation["name"]})
            if authorization in {"exact", "operation"} and operation["effect"] == "destructive":
                raise CLIAuthorizationRequired("破坏性 CLI 操作只允许逐次授权", data={"authorization_required": True, "options": ["once"], "effect": operation["effect"]})
            if authorization in {"exact", "operation"}:
                roots_for_grant = [str(working_dir)] if authorization == "operation" else [str(item) for item in (paths or [working_dir])]
                grant = {"provider_id": provider_id, "scope": authorization, "effect": operation["effect"], "operation": operation["name"], "command_hash": hashlib.sha256(_json(argv).encode("utf-8")).hexdigest(), "roots": roots_for_grant, "created_at": int(time.time())}
                if authorization == "operation":
                    grant.pop("command_hash", None)
                policy.setdefault("grants", []).append(grant)
                policy_store.save(policy)
        executable = manifest["executable"]
        resolved = executable if Path(executable).is_absolute() else shutil.which(executable)
        if not resolved:
            raise CLIValidationError(f"找不到 CLI 可执行文件: {executable}")
        started = time.perf_counter()
        completed = subprocess.run([resolved, *argv], cwd=str(working_dir), capture_output=True, text=True, timeout=120, check=False, shell=False)
        result = {"provider_id": provider_id, "operation": operation["name"], "argv": [resolved, *argv], "cwd": str(working_dir), "returncode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr, "duration_ms": round((time.perf_counter() - started) * 1000, 2), "authorization": authorization or "default"}
        self._append_audit(chat_service_id, {**result, "effect": operation["effect"]})
        return result
