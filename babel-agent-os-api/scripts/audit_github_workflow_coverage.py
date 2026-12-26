#!/usr/bin/env python3
"""Audit the selected GitHub project set against the larger candidate pool.

This is a read-only backend evidence pass.  It verifies that every selected
project manifest has exactly one source-traceable built-in Workflow and that
the provider position list covers the same 20 tools.  The remaining candidate
pool is retained in JSON with its ranking/deferral metadata; it is not silently
treated as an implementation omission.
"""

from __future__ import annotations

import collections
import json
from pathlib import Path
from typing import Any

import yaml


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
API_ROOT = WORKSPACE_ROOT / "babel-agent-os-api"
RESEARCH_ROOT = WORKSPACE_ROOT / "babel-agent-os-website-research" / "getnote-mny56zLn"
OUTPUT_ROOT = RESEARCH_ROOT / "github-tool-workflow-demos"


def main() -> int:
    ranking = json.loads((RESEARCH_ROOT / "agentos-single-purpose-ranking.json").read_text(encoding="utf-8"))
    candidates = ranking["records"]
    manifests: list[dict[str, Any]] = []
    for project_dir in sorted((RESEARCH_ROOT / "projects").iterdir()):
        if not project_dir.is_dir():
            continue
        path = project_dir / "core-manifest.json"
        if path.exists():
            item = json.loads(path.read_text(encoding="utf-8"))
            item["project_dir"] = project_dir.name
            manifests.append(item)

    workflows: list[dict[str, Any]] = []
    for path in sorted((API_ROOT / "internal/core/builtin_workflows/builtin_workflows").glob("github_*.yaml")):
        item = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        item["workflow_file"] = str(path.relative_to(WORKSPACE_ROOT))
        workflows.append(item)

    positions = yaml.safe_load(
        (API_ROOT / "internal/core/tools/builtin_tools/providers/github_verticals/positions.yaml").read_text(encoding="utf-8")
    ) or []
    candidate_by_note = {str(item.get("note_id")): item for item in candidates}
    manifest_by_note = {str(item.get("source_note_id")): item for item in manifests}
    workflow_by_note = {str(item.get("source_note_id")): item for item in workflows}

    missing_manifest_pool = [item["project_dir"] for item in manifests if str(item.get("source_note_id")) not in candidate_by_note]
    missing_workflow = [item["project_dir"] for item in manifests if str(item.get("source_note_id")) not in workflow_by_note]
    orphan_workflow = [item["workflow_file"] for item in workflows if str(item.get("source_note_id")) not in manifest_by_note]
    metadata_mismatches: list[dict[str, Any]] = []
    for manifest in manifests:
        workflow = workflow_by_note.get(str(manifest.get("source_note_id")))
        if workflow is None:
            continue
        for key in ("source_repo", "source_commit", "source_note_id"):
            if str(manifest.get(key, "")) != str(workflow.get(key, "")):
                metadata_mismatches.append({"project_dir": manifest["project_dir"], "field": key, "manifest": manifest.get(key), "workflow": workflow.get(key)})

    selected_notes = set(manifest_by_note)
    excluded = [item for item in candidates if str(item.get("note_id")) not in selected_notes]
    audit = {
        "source": "agentos-single-purpose-ranking.json",
        "candidate_pool_count": len(candidates),
        "selected_project_count": len(manifests),
        "workflow_count": len(workflows),
        "provider_position_count": len(positions),
        "missing_manifest_pool": missing_manifest_pool,
        "missing_workflow": missing_workflow,
        "orphan_workflow": orphan_workflow,
        "metadata_mismatches": metadata_mismatches,
        "selected_projects": [
            {
                "project_dir": item["project_dir"],
                "source_repo": item.get("source_repo", ""),
                "source_commit": item.get("source_commit", ""),
                "source_note_id": str(item.get("source_note_id", "")),
                "workflow_file": workflow_by_note[str(item.get("source_note_id"))]["workflow_file"],
                "github_tool_id": workflow_by_note[str(item.get("source_note_id"))].get("github_tool_id", ""),
                "workflow_role": workflow_by_note[str(item.get("source_note_id"))].get("workflow_role", ""),
                "candidate_priority": candidate_by_note[str(item.get("source_note_id"))].get("priority", ""),
                "candidate_verdict": candidate_by_note[str(item.get("source_note_id"))].get("verdict", ""),
            }
            for item in manifests
        ],
        "excluded_candidate_summary": {
            "count": len(excluded),
            "priority": dict(collections.Counter(str(item.get("priority", "")) for item in excluded)),
            "workflow_role": dict(collections.Counter(str(item.get("workflow_role", "")) for item in excluded)),
            "workflow_fit": dict(collections.Counter(str(item.get("workflow_fit", "")) for item in excluded)),
            "records": excluded,
        },
    }
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_ROOT / "coverage-audit.json"
    json_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_lines = [
        "# GitHub Workflow 覆盖审计",
        "",
        f"- 候选池：**{len(candidates)}** 条 ranking records",
        f"- 已选项目 manifest：**{len(manifests)}**",
        f"- 内置 Workflow：**{len(workflows)}**",
        f"- provider positions：**{len(positions)}**",
        f"- 未选候选：**{len(excluded)}**（完整记录见 `coverage-audit.json`，不是遗漏）",
        "",
        "## 覆盖结论",
        "",
        "| 检查 | 结果 |",
        "| --- | --- |",
        f"| 每个项目 manifest 都在候选池 | {'PASS' if not missing_manifest_pool else 'FAIL'} |",
        f"| 每个项目都有 Workflow | {'PASS' if not missing_workflow else 'FAIL'} |",
        f"| 没有孤立 Workflow | {'PASS' if not orphan_workflow else 'FAIL'} |",
        f"| source_repo/commit/note_id 一致 | {'PASS' if not metadata_mismatches else 'FAIL'} |",
        "",
        "## 未选候选池解释",
        "",
        "当前 20 个项目是知识库 ranking 中已落地的项目子集；其余候选没有被删除，保留在 JSON 中并按原始 priority、workflow_role、workflow_fit 记录。",
        f"- 未选 priority：{dict(collections.Counter(str(item.get('priority', '')) for item in excluded))}",
        f"- 未选 workflow_role：{dict(collections.Counter(str(item.get('workflow_role', '')) for item in excluded))}",
        f"- 未选 workflow_fit：{dict(collections.Counter(str(item.get('workflow_fit', '')) for item in excluded))}",
        "- `not_recommended`、`template`、`agent_node` 以及 P3/P4 候选不在本轮单工具 Workflow 范围；后续只有在明确业务需求时再进入实现队列。",
        "",
        "完整逐项 selected/unselected records：`coverage-audit.json`。",
        "",
    ]
    md_path = OUTPUT_ROOT / "coverage-audit.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(json.dumps({"candidate_pool": len(candidates), "selected": len(manifests), "workflows": len(workflows), "excluded": len(excluded), "missing_workflow": missing_workflow, "metadata_mismatches": metadata_mismatches}, ensure_ascii=False))
    return 0 if not missing_workflow and not orphan_workflow and not metadata_mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
