"""Cross-platform local file tools for the local AgentOS runtime.

The tools intentionally distinguish workspace files from explicitly authorised
absolute paths.  Workspace files always live below ``BABEL_AGENT_OS_LOCAL_FILES_DIR``;
an external path only becomes available when the workflow passes
``allow_external_path=True`` as part of the call.
"""

from __future__ import annotations

import json
import mimetypes
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from docx import Document
from langchain_core.tools import ArgsSchema, BaseTool, ToolException
from openpyxl import load_workbook
from pydantic import BaseModel, Field, PrivateAttr
from pypdf import PdfReader

from internal.lib.helper import add_attribute
from internal.service.storage.local_storage import LocalStorageService


MAX_FILE_BYTES = 25 * 1024 * 1024
TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".csv", ".json", ".yaml", ".yml", ".toml",
    ".ini", ".log", ".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".htm",
    ".css", ".xml", ".sql", ".sh", ".bat", ".ps1", ".rst",
}


class ReadUploadedFileArgs(BaseModel):
    file: dict[str, Any] = Field(
        description="工作流中上传的单个文件变量",
        json_schema_extra={"workflow_type": "file"},
    )
    max_chars: int = Field(default=12_000, ge=100, le=100_000, description="最多返回的字符数")


class ReadUploadedFolderArgs(BaseModel):
    files: list[dict[str, Any]] = Field(
        description="工作流中通过文件夹选择器导入的文件变量",
        json_schema_extra={"workflow_type": "list[file]"},
    )
    max_files: int = Field(default=100, ge=1, le=500, description="最多读取的文件数")
    max_chars_per_file: int = Field(default=4_000, ge=100, le=50_000, description="每个文件最多返回的字符数")


class ReadLocalPathArgs(BaseModel):
    path: str = Field(description="本机文件绝对路径，或工作区内的相对路径")
    allow_external_path: bool = Field(default=False, description="读取工作区外绝对路径时必须显式开启")
    max_chars: int = Field(default=12_000, ge=100, le=100_000, description="最多返回的字符数")


class ListLocalDirectoryArgs(BaseModel):
    path: str = Field(description="本机文件夹绝对路径，或工作区内的相对路径")
    allow_external_path: bool = Field(default=False, description="读取工作区外绝对路径时必须显式开启")
    max_entries: int = Field(default=200, ge=1, le=1_000, description="最多列出的文件数量")


class CopyToWorkspaceArgs(BaseModel):
    source_path: str = Field(description="要复制的本机文件绝对路径，或工作区内的相对路径")
    destination_key: str = Field(
        default="",
        description="目标工作区相对路径；留空时自动放入 local-tools/copies 目录",
    )
    allow_external_path: bool = Field(default=False, description="复制工作区外绝对路径时必须显式开启")


class DeleteLocalFileArgs(BaseModel):
    path: str = Field(description="要删除的本机文件绝对路径，或工作区内的相对路径")
    allow_external_path: bool = Field(default=False, description="删除工作区外绝对路径时必须显式开启")
    confirm_delete: bool = Field(default=False, description="确认后才执行；文件会移入本地回收区而非直接销毁")


def _workspace_root() -> Path:
    return LocalStorageService._root()


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _resolve_path(raw_path: str, *, allow_external_path: bool) -> Path:
    if not raw_path or not raw_path.strip():
        raise ToolException("必须提供文件或文件夹路径")

    root = _workspace_root()
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve(strict=False)

    if _is_within(resolved, root):
        return resolved
    if not allow_external_path:
        raise ToolException("工作区外路径必须将 allow_external_path 设为 true 后才能访问")
    return resolved


def _workspace_file(file: dict[str, Any]) -> tuple[Path, str]:
    key = str(file.get("key") or "").strip()
    if not key:
        raise ToolException("上传文件缺少 key，无法读取")
    path = _resolve_path(key, allow_external_path=False)
    if not path.is_file():
        raise ToolException(f"工作区文件不存在：{key}")
    return path, key


def _ensure_readable_file(path: Path) -> None:
    if not path.exists():
        raise ToolException(f"文件不存在：{path}")
    if not path.is_file():
        raise ToolException("该路径不是文件")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ToolException(f"文件超过 {MAX_FILE_BYTES // 1024 // 1024}MB，暂不读取")


def _truncate(text: str, max_chars: int) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars], True


def _read_plain_text(path: Path, max_chars: int) -> tuple[str, bool]:
    byte_limit = max_chars * 4 + 4_096
    with path.open("rb") as handle:
        raw = handle.read(byte_limit)
        has_more = bool(handle.read(1))
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            text = raw.decode(encoding)
            content, truncated = _truncate(text, max_chars)
            return content, truncated or has_more
        except UnicodeDecodeError:
            continue
    raise ToolException("无法识别该文本文件的编码")


def _read_pdf(path: Path, max_chars: int) -> tuple[str, bool]:
    reader = PdfReader(str(path))
    chunks: list[str] = []
    for page in reader.pages:
        chunks.append(page.extract_text() or "")
        content, truncated = _truncate("\n".join(chunks), max_chars)
        if truncated:
            return content, True
    return "\n".join(chunks), False


def _read_docx(path: Path, max_chars: int) -> tuple[str, bool]:
    document = Document(str(path))
    content, truncated = _truncate("\n".join(paragraph.text for paragraph in document.paragraphs), max_chars)
    return content, truncated


def _read_xlsx(path: Path, max_chars: int) -> tuple[str, bool]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    chunks: list[str] = []
    try:
        for worksheet in workbook.worksheets:
            chunks.append(f"# {worksheet.title}")
            for row in worksheet.iter_rows(values_only=True):
                chunks.append("\t".join("" if value is None else str(value) for value in row))
                content, truncated = _truncate("\n".join(chunks), max_chars)
                if truncated:
                    return content, True
    finally:
        workbook.close()
    return "\n".join(chunks), False


def _read_content(path: Path, max_chars: int) -> tuple[str, bool, str]:
    _ensure_readable_file(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        content, truncated = _read_pdf(path, max_chars)
        return content, truncated, "pdf"
    if suffix == ".docx":
        content, truncated = _read_docx(path, max_chars)
        return content, truncated, "docx"
    if suffix in {".xlsx", ".xlsm"}:
        content, truncated = _read_xlsx(path, max_chars)
        return content, truncated, "xlsx"
    if suffix == ".doc":
        raise ToolException("暂不支持直接读取 .doc；请先转换为 .docx、PDF 或文本文件")
    if suffix and suffix not in TEXT_EXTENSIONS:
        raise ToolException(f"暂不支持读取 {suffix} 格式的内容")
    content, truncated = _read_plain_text(path, max_chars)
    return content, truncated, "text"


def _file_result(path: Path, content: str, truncated: bool, reader: str, *, key: str | None = None, relative_path: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": path.name,
        "size": path.stat().st_size,
        "mime_type": mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        "reader": reader,
        "content": content,
        "truncated": truncated,
    }
    if key:
        payload["key"] = key
        payload["file_url"] = LocalStorageService.get_file_url(key)
    if relative_path:
        payload["relative_path"] = relative_path
    return payload


def _output_key(destination_key: str, source: Path) -> str:
    if destination_key.strip():
        candidate = Path(destination_key.strip())
        if candidate.is_absolute() or ".." in candidate.parts or not candidate.parts:
            raise ToolException("destination_key 必须是工作区内的相对路径")
        return candidate.as_posix()
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"local-tools/copies/{timestamp}-{uuid.uuid4().hex[:10]}-{source.name}"


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


class LocalFileTool(BaseTool):
    """Base tool with a workspace that is always owned by one account at runtime."""

    account_id: str = ""
    storage_root: str = ""
    storage_key_prefix: str = ""
    _file_artifact_service: Any = PrivateAttr(default=None)

    def _storage_root(self) -> Path:
        return Path(self.storage_root).expanduser().resolve() if self.storage_root else _workspace_root()

    def _workspace_root(self) -> Path:
        root = self._storage_root()
        if not self.storage_key_prefix:
            return root
        return (root / self.storage_key_prefix).resolve()

    def _resolve_path(self, raw_path: str, *, allow_external_path: bool) -> Path:
        if not raw_path or not raw_path.strip():
            raise ToolException("必须提供文件或文件夹路径")
        root = self._workspace_root()
        candidate = Path(raw_path).expanduser()
        if not candidate.is_absolute():
            candidate = root / candidate
        resolved = candidate.resolve(strict=False)
        if _is_within(resolved, root):
            return resolved
        if not allow_external_path:
            raise ToolException("工作区外路径必须将 allow_external_path 设为 true 后才能访问")
        return resolved

    def _workspace_file(self, file: dict[str, Any]) -> tuple[Path, str]:
        key = str(file.get("key") or "").strip()
        if not key:
            raise ToolException("上传文件缺少 key，无法读取")
        if self.storage_key_prefix:
            expected_prefix = f"{self.storage_key_prefix.rstrip('/')}/"
            if not key.startswith(expected_prefix):
                key = self._adopt_legacy_upload(key) or ""
                if not key.startswith(expected_prefix):
                    raise ToolException("上传文件不属于当前用户工作区")
            path = (self._storage_root() / key).resolve()
            if not _is_within(path, self._workspace_root()):
                raise ToolException("上传文件路径无效")
        else:
            path = self._resolve_path(key, allow_external_path=False)
        if not path.is_file():
            raise ToolException(f"工作区文件不存在：{key}")
        return path, key

    def _adopt_legacy_upload(self, legacy_key: str) -> str | None:
        if not self.account_id or self._file_artifact_service is None:
            return None
        try:
            return self._file_artifact_service.adopt_legacy_upload(
                UUID(self.account_id),
                legacy_key,
                storage_root=self._storage_root(),
                destination_prefix=self.storage_key_prefix,
            )
        except (ValueError, OSError):
            return None

    def _storage_key(self, relative_key: str) -> str:
        candidate = Path(relative_key.strip())
        if not relative_key.strip() or candidate.is_absolute() or ".." in candidate.parts:
            raise ToolException("目标路径必须是工作区内的相对路径")
        relative = candidate.as_posix()
        if not self.storage_key_prefix:
            return relative
        if relative.startswith(f"{self.storage_key_prefix.rstrip('/')}/"):
            raise ToolException("目标路径不应重复包含用户工作区前缀")
        return f"{self.storage_key_prefix.rstrip('/')}/{relative}"

    def _storage_path(self, key: str) -> Path:
        path = (self._storage_root() / key).resolve()
        if not _is_within(path, self._workspace_root()):
            raise ToolException("工作区文件路径无效")
        return path

    def _with_file_url(self, payload: dict[str, Any], path: Path, key: str, source_type: str) -> dict[str, Any]:
        if not self.account_id or self._file_artifact_service is None:
            return payload
        try:
            artifact = self._file_artifact_service.create_or_update(
                UUID(self.account_id),
                key,
                name=path.name,
                mime_type=str(payload.get("mime_type") or ""),
                size=path.stat().st_size,
                source_type=source_type,
            )
        except ValueError as exc:
            raise ToolException("当前用户标识无效") from exc
        payload["artifact_id"] = str(artifact.id)
        payload["file_url"] = self._file_artifact_service.download_url(artifact)
        return payload

    def _file_result(self, path: Path, content: str, truncated: bool, reader: str, *, key: str | None = None, relative_path: str | None = None) -> dict[str, Any]:
        payload = _file_result(path, content, truncated, reader, key=key, relative_path=relative_path)
        return self._with_file_url(payload, path, key, "local_file") if key else payload


def _build_local_tool(tool_cls: type[LocalFileTool], kwargs: dict[str, Any]) -> LocalFileTool:
    tool = tool_cls(  # type: ignore[call-arg]
        account_id=str(kwargs.get("account_id") or ""),
        storage_root=str(kwargs.get("storage_root") or ""),
        storage_key_prefix=str(kwargs.get("storage_key_prefix") or ""),
    )
    tool._file_artifact_service = kwargs.get("file_artifact_service")
    return tool


@add_attribute("args_schema", ReadUploadedFileArgs)
def read_uploaded_file(**kwargs) -> BaseTool:
    return _build_local_tool(ReadUploadedFileTool, kwargs)


class ReadUploadedFileTool(LocalFileTool):
    name: str = "read_uploaded_file"
    description: str = "读取工作流中用户上传的文件内容，支持文本、PDF、DOCX 和 XLSX。"
    args_schema: ArgsSchema | None = ReadUploadedFileArgs

    def _run(self, file: dict[str, Any], max_chars: int = 12_000, **kwargs) -> str:
        path, key = self._workspace_file(file)
        content, truncated, reader = _read_content(path, max_chars)
        return _json(self._file_result(path, content, truncated, reader, key=key, relative_path=file.get("relative_path")))


@add_attribute("args_schema", ReadUploadedFolderArgs)
def read_uploaded_folder(**kwargs) -> BaseTool:
    return _build_local_tool(ReadUploadedFolderTool, kwargs)


class ReadUploadedFolderTool(LocalFileTool):
    name: str = "read_uploaded_folder"
    description: str = "读取用户选择文件夹后导入的多个文件内容。"
    args_schema: ArgsSchema | None = ReadUploadedFolderArgs

    def _run(self, files: list[dict[str, Any]], max_files: int = 100, max_chars_per_file: int = 4_000, **kwargs) -> str:
        results: list[dict[str, Any]] = []
        skipped: list[dict[str, str]] = []
        for file in files[:max_files]:
            try:
                path, key = self._workspace_file(file)
                content, truncated, reader = _read_content(path, max_chars_per_file)
                results.append(self._file_result(path, content, truncated, reader, key=key, relative_path=file.get("relative_path")))
            except ToolException as exc:
                skipped.append({"name": str(file.get("name") or file.get("key") or "未知文件"), "reason": str(exc)})
        return _json({"files": results, "skipped": skipped, "truncated_file_count": max(0, len(files) - max_files)})


@add_attribute("args_schema", ReadLocalPathArgs)
def read_local_path(**kwargs) -> BaseTool:
    return _build_local_tool(ReadLocalPathTool, kwargs)


class ReadLocalPathTool(LocalFileTool):
    name: str = "read_local_path"
    description: str = "读取本机文件路径内容。访问工作区外路径时必须显式确认。"
    args_schema: ArgsSchema | None = ReadLocalPathArgs

    def _run(self, path: str, allow_external_path: bool = False, max_chars: int = 12_000, **kwargs) -> str:
        resolved = self._resolve_path(path, allow_external_path=allow_external_path)
        content, truncated, reader = _read_content(resolved, max_chars)
        return _json(_file_result(resolved, content, truncated, reader))


@add_attribute("args_schema", ListLocalDirectoryArgs)
def list_local_directory(**kwargs) -> BaseTool:
    return _build_local_tool(ListLocalDirectoryTool, kwargs)


class ListLocalDirectoryTool(LocalFileTool):
    name: str = "list_local_directory"
    description: str = "列出本机文件夹中的一级文件和子目录。访问工作区外路径时必须显式确认。"
    args_schema: ArgsSchema | None = ListLocalDirectoryArgs

    def _run(self, path: str, allow_external_path: bool = False, max_entries: int = 200, **kwargs) -> str:
        directory = self._resolve_path(path, allow_external_path=allow_external_path)
        if not directory.exists():
            raise ToolException(f"文件夹不存在：{directory}")
        if not directory.is_dir():
            raise ToolException("该路径不是文件夹")
        all_entries = sorted(directory.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))
        entries = []
        for entry in all_entries[:max_entries]:
            entries.append({
                "name": entry.name,
                "kind": "directory" if entry.is_dir() else "file",
                "size": None if entry.is_dir() else entry.stat().st_size,
            })
        return _json({"path": str(directory), "entries": entries, "truncated": len(all_entries) > max_entries})


@add_attribute("args_schema", CopyToWorkspaceArgs)
def copy_to_workspace(**kwargs) -> BaseTool:
    return _build_local_tool(CopyToWorkspaceTool, kwargs)


class CopyToWorkspaceTool(LocalFileTool):
    name: str = "copy_to_workspace"
    description: str = "将本机文件复制到 Babel Agent OS 工作区，并返回可访问的文件 URL。"
    args_schema: ArgsSchema | None = CopyToWorkspaceArgs

    def _run(self, source_path: str, destination_key: str = "", allow_external_path: bool = False, **kwargs) -> str:
        source = self._resolve_path(source_path, allow_external_path=allow_external_path)
        _ensure_readable_file(source)
        key = self._storage_key(_output_key(destination_key, source))
        destination = self._storage_path(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        payload = {
            "name": destination.name,
            "key": key,
            "file_url": LocalStorageService.get_file_url(key),
            "size": destination.stat().st_size,
            "mime_type": mimetypes.guess_type(destination.name)[0] or "application/octet-stream",
        }
        return _json(self._with_file_url(payload, destination, key, "local_file_copy"))


@add_attribute("args_schema", DeleteLocalFileArgs)
def delete_local_file(**kwargs) -> BaseTool:
    return _build_local_tool(DeleteLocalFileTool, kwargs)


class DeleteLocalFileTool(LocalFileTool):
    name: str = "delete_local_file"
    description: str = "将本机文件移入 Babel Agent OS 本地回收区。必须显式确认，且不会直接永久删除。"
    args_schema: ArgsSchema | None = DeleteLocalFileArgs

    def _run(self, path: str, allow_external_path: bool = False, confirm_delete: bool = False, **kwargs) -> str:
        if not confirm_delete:
            raise ToolException("删除前必须将 confirm_delete 设为 true")
        source = self._resolve_path(path, allow_external_path=allow_external_path)
        _ensure_readable_file(source)
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        trash_key = self._storage_key(f"local-tools/trash/{timestamp}-{uuid.uuid4().hex[:10]}-{source.name}")
        trash_path = self._storage_path(trash_key)
        trash_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(trash_path))
        payload = {
            "deleted": True,
            "permanently_deleted": False,
            "original_path": str(source),
            "trash_key": trash_key,
            "recovery_url": LocalStorageService.get_file_url(trash_key),
        }
        return _json(self._with_file_url(payload, trash_path, trash_key, "local_file_trash"))
