from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from .._common import ToolException, as_json, read_text


class SkillSpectorInput(BaseModel):
    skill_path: str = Field(description="Skill 文件或目录路径")


class SkillSpectorTool(BaseTool):
    name: str = "github_skillspector_scan"
    description: str = "静态扫描一个 Agent Skill，返回高风险代码与权限模式。"
    args_schema: Any = SkillSpectorInput

    def _run(self, skill_path: str) -> str:
        root = Path(skill_path).expanduser().resolve()
        files = [root] if root.is_file() else list(root.rglob("*")) if root.is_dir() else []
        findings: list[dict[str, Any]] = []
        patterns = [
            ("high", "LOCAL-DANGEROUS-DELETE", "dangerous_code", r"\brm\s+-rf\b|shutil\.rmtree|os\.remove\(", "破坏性删除"),
            ("high", "LOCAL-REMOTE-EXEC", "supply_chain", r"curl\s+[^\n|]*\|\s*(bash|sh)|wget\s+[^\n|]*\|\s*(bash|sh)", "远程脚本直接执行"),
            ("medium", "LOCAL-CREDENTIAL-ACCESS", "data_exfiltration", r"\b(api[_-]?key|token|password|secret)\b", "凭据或秘密访问"),
            ("medium", "LOCAL-DYNAMIC-EXEC", "dangerous_code", r"\b(subprocess|os\.system|child_process|eval\()", "动态执行或系统命令"),
            ("low", "LOCAL-NETWORK-ACCESS", "network_access", r"\bhttps?://", "网络访问"),
        ]
        for path in files:
            if not path.is_file() or ".git" in path.parts:
                continue
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf", ".zip", ".mp4", ".m4v", ".mov", ".webm", ".mp3", ".wav", ".flac", ".ogg"}:
                continue
            try:
                content = read_text(path, 2 * 1024 * 1024)
            except ToolException:
                continue
            for severity, rule_id, category, expression, label in patterns:
                for match in re.finditer(expression, content, re.IGNORECASE):
                    relative_path = str(path.relative_to(root)) if root.is_dir() else path.name
                    line = content.count("\n", 0, match.start()) + 1
                    findings.append({
                        "rule_id": rule_id,
                        "category": category,
                        "severity": severity,
                        "confidence": 0.85,
                        "kind": label,
                        "message": label,
                        "recommendation": "请在安装或使用前人工审查该内容，并确认其来源和权限范围。",
                        "file": relative_path,
                        "line": line,
                        "location": {"file": relative_path, "start_line": line},
                    })
        return as_json({"path": str(root), "files_scanned": len(files), "findings": findings, "safe_to_install": not any(f["severity"] == "high" for f in findings)})


def github_skillspector_scan(**_: object) -> BaseTool:
    return SkillSpectorTool()
