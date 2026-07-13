#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Code-first project workspace used before a Workflow is compiled.

The module intentionally has no product-tool dependency.  It gives the coding
agent a small, durable project (source, tests and a fixed HTML demo), runs that
project in a separate process, and only exposes a ``main(params)`` function to
the later Workflow compiler.
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_FILES = ("AGENTS.md", "requirement.md", "plan.md", "feedback.md", "app.py", "tests/test_app.py")
EDITABLE_PROJECT_FILES = ("AGENTS.md", "app.py", "tests/test_app.py")
MAX_SOURCE_BYTES = 120_000
MAX_RUNTIME_SECONDS = 8
MAX_RUNTIME_RESULT_BYTES = 2_000_000
SYSTEM_ACCEPTANCE_CONTRACT_VERSION = 3


class CodeFirstProjectError(RuntimeError):
    """Raised when a generated project cannot be built or executed."""


@dataclass(frozen=True)
class ProjectContract:
    """A compact executable contract shared by code, tests and the HTML demo."""

    name: str
    requirement: str
    kind: str
    inputs: list[dict[str, Any]]
    example_input: dict[str, Any]
    output_description: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "requirement": self.requirement,
            "kind": self.kind,
            "inputs": self.inputs,
            "example_input": self.example_input,
            "output_description": self.output_description,
        }


def build_contract(payload: dict[str, Any]) -> ProjectContract:
    """Turn a short requirement into one deliberately small executable schema.

    This is a baseline, not a business-tool planner.  A configured coding model
    may improve the files afterwards, while the deterministic contract keeps a
    one-model/no-model installation immediately usable and testable.
    """

    requirement = _text(payload.get("requirement") or payload.get("source_text"))
    if not requirement:
        raise CodeFirstProjectError("请先描述需要生成的功能")
    name = _text(payload.get("name")) or _first_title(requirement) or "代码项目"
    raw_schema = payload.get("schema")
    requested_schema: dict[str, Any] = raw_schema if isinstance(raw_schema, dict) else {}
    kind = _text(requested_schema.get("kind"))
    haystack = f"{name}\n{requirement}"
    if not kind:
        if re.search(r"(?:markdown|md).{0,20}(?:word|docx)|(?:word|docx).{0,20}(?:markdown|md)|MD转Word", haystack, re.IGNORECASE):
            kind = "markdown_to_docx"
        elif re.search(r"求和|平均|统计|计算|金额|数值", haystack):
            kind = "number_summary"
        elif re.search(r"json|列表|记录|字段|批量|清洗|去重", haystack, re.IGNORECASE):
            kind = "record_normalizer"
        else:
            kind = "text_inspector"

    if kind == "markdown_to_docx":
        return ProjectContract(
            name=name,
            requirement=requirement,
            kind=kind,
            inputs=[{"name": "text", "label": "Markdown 文本", "type": "textarea", "required": True}],
            example_input={"text": "# 示例标题\n\n这是一个 **加粗** 段落。\n\n- 第一项\n- 第二项"},
            output_description="返回受保护下载 URL、文件名、MIME 类型和段落数量；不得返回 Base64。",
        )
    if kind == "number_summary":
        return ProjectContract(
            name=name,
            requirement=requirement,
            kind=kind,
            inputs=[
                {"name": "numbers", "label": "数值列表", "type": "json", "required": True},
                {"name": "operation", "label": "计算方式", "type": "select", "options": ["sum", "average", "min", "max"], "required": False},
            ],
            example_input={"numbers": [12, 18, 30], "operation": "average"},
            output_description="返回数值、数量与所使用的计算方式。",
        )
    if kind == "record_normalizer":
        return ProjectContract(
            name=name,
            requirement=requirement,
            kind=kind,
            inputs=[
                {"name": "records", "label": "记录列表", "type": "json", "required": True},
                {"name": "required_fields", "label": "必填字段", "type": "json", "required": False},
            ],
            example_input={
                "records": [{"name": " Alice ", "email": "A@EXAMPLE.COM"}, {"name": "", "email": ""}],
                "required_fields": ["name"],
            },
            output_description="返回清洗后的记录、有效数量和缺失字段所在行。",
        )
    return ProjectContract(
        name=name,
        requirement=requirement,
        kind="text_inspector",
        inputs=[{"name": "text", "label": "输入文本", "type": "textarea", "required": True}],
        example_input={"text": "第一行内容。\n第二行内容，保留有用信息。"},
        output_description="返回去除空白后的文本、行数、字符数和预览。",
    )


def materialize_project(workspace: Path, contract: ProjectContract) -> dict[str, str]:
    """Write the minimum project files and return their durable snapshots."""

    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "tests").mkdir(exist_ok=True)
    files = {
        "AGENTS.md": _agents_instructions(contract),
        "requirement.md": _requirement_context(contract),
        "plan.md": _plan_context(contract),
        "feedback.md": "# 试运行反馈\n\n尚无用户试运行反馈。\n",
        "app.py": render_app_source(contract),
        "tests/test_app.py": render_test_source(contract),
    }
    for relative_path, content in files.items():
        target = _safe_file(workspace, relative_path)
        target.write_text(content, encoding="utf-8")
    return files


def ensure_project_context(workspace: Path, contract: ProjectContract) -> None:
    """Backfill durable memory files without replacing existing code or rules."""

    context_files = {
        "requirement.md": _requirement_context(contract),
        "plan.md": _plan_context(contract),
        "feedback.md": "# 试运行反馈\n\n尚无用户试运行反馈。\n",
    }
    for relative_path, content in context_files.items():
        target = _safe_file(workspace, relative_path)
        if target.is_file():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def read_project_files(workspace: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in PROJECT_FILES:
        target = _safe_file(workspace, path)
        if target.is_file():
            files[path] = target.read_text(encoding="utf-8")
    return files


def restore_project_snapshot(workspace: Path, files: dict[str, Any]) -> None:
    """Restore a persisted project snapshot without widening agent write rights."""

    for relative_path, content in files.items():
        if relative_path not in PROJECT_FILES or not isinstance(content, str):
            continue
        target = _safe_file(workspace, relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def write_project_file(workspace: Path, relative_path: str, content: str) -> None:
    """The only code-writing primitive exposed to the coding subagent."""

    if relative_path not in EDITABLE_PROJECT_FILES:
        raise CodeFirstProjectError("Coding Agent 只能修改 app.py、tests/test_app.py 或 AGENTS.md")
    if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise CodeFirstProjectError("代码文件为空或超过大小限制")
    if relative_path == "app.py":
        validate_app_source(content)
    target = _safe_file(workspace, relative_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def restore_project_baseline(workspace: Path, contract: ProjectContract) -> dict[str, str]:
    """Restore only executable files, preserving durable task memory files."""

    baseline = {
        "app.py": render_app_source(contract),
        "tests/test_app.py": render_test_source(contract),
    }
    for relative_path, content in baseline.items():
        write_project_file(workspace, relative_path, content)
    return read_project_files(workspace)


def append_project_feedback(workspace: Path, feedback: str, run: dict[str, Any]) -> None:
    """Persist user-visible test evidence for the next repair pass."""

    target = _safe_file(workspace, "feedback.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    previous = target.read_text(encoding="utf-8") if target.is_file() else "# 试运行反馈\n"
    evidence = json.dumps(run, ensure_ascii=False, indent=2)
    target.write_text(
        f"{previous.rstrip()}\n\n## {datetime_now_text()}\n\n用户描述：{feedback}\n\n本轮测试证据：\n```json\n{evidence}\n```\n",
        encoding="utf-8",
    )


def datetime_now_text() -> str:
    """Avoid another persistence dependency for a human-readable feedback stamp."""

    from datetime import datetime

    return datetime.now().isoformat(timespec="seconds")


def validate_app_source(source: str) -> list[str]:
    """Keep the runtime contract narrow enough to compile into one Code node."""

    errors: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"Python 语法错误：{exc.msg}"]
    main = next((node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main"), None)
    other_functions = [node.name for node in tree.body if isinstance(node, ast.FunctionDef) and node.name != "main"]
    if other_functions:
        errors.append("app.py 不能声明额外顶层函数：" + ", ".join(other_functions))
    if main is None:
        errors.append("app.py 必须提供 main(params) 函数")
    elif len(main.args.args) != 1 or main.args.args[0].arg != "params":
        errors.append("main 必须只接收 params 参数")
    if not any(isinstance(node, ast.Return) for node in ast.walk(main)) if main else True:
        errors.append("main 必须返回 JSON 可序列化的字典")
    has_cli_entrypoint = any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
        and len(node.test.ops) == 1
        and isinstance(node.test.ops[0], ast.Eq)
        and len(node.test.comparators) == 1
        and isinstance(node.test.comparators[0], ast.Constant)
        and node.test.comparators[0].value == "__main__"
        and any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "print"
            for child in node.body
            for call in ast.walk(child)
        )
        for node in tree.body
    )
    if not has_cli_entrypoint:
        errors.append("app.py 必须保留从 stdin 读取 JSON 并向 stdout 输出 JSON 的 __main__ 入口")
    return errors


def run_quality_gate(workspace: Path) -> dict[str, Any]:
    """Compile and run generated unit tests in the isolated project directory."""

    app_path = _safe_file(workspace, "app.py")
    if not app_path.is_file():
        return {"passed": False, "compile": "app.py 不存在", "tests": ""}
    source = app_path.read_text(encoding="utf-8")
    validation_errors = validate_app_source(source)
    if validation_errors:
        return {"passed": False, "compile": "; ".join(validation_errors), "tests": ""}
    compile_result = _run([sys.executable, "-m", "py_compile", "app.py"], workspace)
    if compile_result.returncode != 0:
        return {"passed": False, "compile": _process_output(compile_result), "tests": ""}
    test_result = _run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], workspace)
    return {
        "passed": test_result.returncode == 0,
        "compile": "passed",
        "tests": _process_output(test_result),
        "return_code": test_result.returncode,
    }


def execute_project(workspace: Path, params: dict[str, Any]) -> dict[str, Any]:
    """Run the project through its command-line boundary, never via ``exec``."""

    result = _run([sys.executable, "app.py"], workspace, json.dumps(params, ensure_ascii=False))
    if result.returncode != 0:
        raise CodeFirstProjectError(_process_output(result) or "代码项目执行失败")
    output = (result.stdout or "").strip()
    if len(output.encode("utf-8")) > MAX_RUNTIME_RESULT_BYTES:
        raise CodeFirstProjectError(f"app.py 输出超过 {MAX_RUNTIME_RESULT_BYTES // 1_000_000}MB 限制")
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError as exc:
        raise CodeFirstProjectError("app.py 必须只输出 JSON 结果") from exc
    if not isinstance(parsed, dict):
        raise CodeFirstProjectError("app.py 的 main 结果必须是对象")
    return parsed


def validate_contract_output(
        output: dict[str, Any],
        contract: dict[str, Any],
        workspace: Path | None = None,
) -> list[str]:
    """Check the executable result against the fixed HTML demo contract."""

    kind = str(contract.get("kind") or "text_inspector")
    if kind == "markdown_to_docx":
        errors: list[str] = []
        if any("base64" in str(key).lower() for key in output):
            errors.append("Word 结果禁止包含 Base64，必须返回生成文件路径")
        raw_path = output.get("file_path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            errors.append("Word 结果必须包含非空 file_path")
        elif workspace is not None:
            path = Path(raw_path).expanduser()
            if not path.is_absolute():
                path = workspace / path
            path = path.resolve()
            root = workspace.resolve()
            if root not in path.parents:
                errors.append("Word 生成文件必须位于项目工作区内")
            elif not path.is_file() or path.stat().st_size <= 0:
                errors.append("Word 生成文件不存在或为空")
        if not isinstance(output.get("filename"), str) or not output["filename"].endswith(".docx"):
            errors.append("Word 结果必须包含 .docx 文件名")
        if not isinstance(output.get("mime_type"), str) or "wordprocessingml.document" not in output["mime_type"]:
            errors.append("Word 结果必须包含正确的 mime_type")
        return errors
    if kind == "number_summary":
        required = ("value", "count", "operation")
    elif kind == "record_normalizer":
        required = ("items", "count", "missing_rows")
    else:
        required = ("text", "line_count", "character_count", "preview")
    return [f"结果缺少字段 {field}" for field in required if field not in output]


def run_system_acceptance(workspace: Path, contract: dict[str, Any]) -> dict[str, Any]:
    """Run tests plus one real CLI execution before a user can test the project."""

    quality = run_quality_gate(workspace)
    result: dict[str, Any] = {
        "passed": bool(quality.get("passed")),
        "contract_version": SYSTEM_ACCEPTANCE_CONTRACT_VERSION,
        "quality_gate": quality,
        "input": dict(contract.get("example_input") or {}),
        "output": {},
        "output_validation": {"passed": False, "errors": []},
        "error": "",
    }
    if not result["passed"]:
        result["error"] = str(quality.get("compile") or quality.get("tests") or "自动质量检查失败")
        return result
    try:
        result["output"] = execute_project(workspace, result["input"])
        output_errors = validate_contract_output(result["output"], contract, workspace)
        result["output_validation"] = {"passed": not output_errors, "errors": output_errors}
        if output_errors:
            result["passed"] = False
            result["error"] = "；".join(output_errors)
    except CodeFirstProjectError as exc:
        result["passed"] = False
        result["error"] = str(exc)
    return result


def workflow_code_from_project(source: str) -> str:
    """Adapt the project entrypoint to the stricter Workflow Code-node contract."""

    errors = validate_app_source(source)
    if errors:
        raise CodeFirstProjectError("；".join(errors))
    tree = ast.parse(source)
    main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
    # Workflow code nodes permit exactly one top-level function.  Preserve
    # ordinary project imports by moving them inside main, then make every
    # return value the node's required ``output`` variable.
    imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
    main.body = [*imports, *main.body]

    class WrapReturn(ast.NodeTransformer):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:  # noqa: N802 - ast API naming
            # ``main`` may define helpers.  Their return values are internal
            # implementation details and must keep their original shape.
            return node

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AST:  # noqa: N802 - ast API naming
            return node

        def visit_Lambda(self, node: ast.Lambda) -> ast.AST:  # noqa: N802 - ast API naming
            return node

        def visit_Return(self, node: ast.Return) -> ast.Return:  # noqa: N802 - ast API naming
            value = node.value or ast.Constant(value=None)
            return ast.copy_location(
                ast.Return(value=ast.Dict(keys=[ast.Constant(value="output")], values=[value])),
                node,
            )

    # Do not visit the ``main`` FunctionDef itself: that would recursively
    # wrap returns from nested helpers as well.  Only transform returns that
    # belong to main's own statements (including its if/try branches).
    wrapper = WrapReturn()
    main.body = [wrapper.visit(statement) for statement in main.body]
    ast.fix_missing_locations(main)
    return ast.unparse(main) + "\n"


def render_demo_html(contract: dict[str, Any], execute_url: str, feedback_url: str) -> str:
    """Render the deliberately fixed input -> output test page."""

    escaped_contract = json.dumps(contract, ensure_ascii=False).replace("</", "<\\/")
    escaped_execute = json.dumps(execute_url, ensure_ascii=False)
    escaped_feedback = json.dumps(feedback_url, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>试运行</title><style>
body{{font-family:ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,'PingFang SC';margin:0;background:#fff;color:#182230}}main{{max-width:760px;margin:0 auto;padding:24px 16px}}h1{{font-size:22px;margin:0 0 20px}}h2{{font-size:15px;margin:0 0 10px}}section{{margin:0 0 24px}}label{{display:block;font-weight:600;margin:14px 0 6px}}textarea,select{{box-sizing:border-box;width:100%;padding:10px;border:1px solid #d7dce5;border-radius:6px;font:inherit}}textarea{{min-height:96px}}button{{border:0;border-radius:6px;background:#165dff;color:#fff;padding:10px 16px;font:inherit;cursor:pointer}}button.secondary{{background:#fff;color:#165dff;border:1px solid #b9c8ff;margin-left:8px}}pre{{white-space:pre-wrap;background:#f6f7f9;color:#182230;padding:14px;border-radius:6px;min-height:40px;overflow:auto}}</style></head>
<body><main><h1 id="title"></h1><section><h2>输入</h2><div id="form"></div><p><button id="run">提交</button></p></section><section><h2>输出</h2><pre id="output">尚未运行</pre></section><section><h2>继续修改</h2><textarea id="feedback" placeholder="描述需要调整的内容"></textarea><p><button class="secondary" id="send">提交修改</button></p></section></main>
<script>const contract={escaped_contract},executeUrl={escaped_execute},feedbackUrl={escaped_feedback};const form=document.querySelector('#form'),out=document.querySelector('#output');document.querySelector('#title').textContent=contract.name;for(const field of contract.inputs){{const label=document.createElement('label');label.textContent=field.label;let el;if(field.type==='select'){{el=document.createElement('select');for(const v of field.options||[]){{const o=document.createElement('option');o.value=v;o.textContent=v;el.appendChild(o)}}}}else{{el=document.createElement('textarea');el.value=JSON.stringify(contract.example_input[field.name]??'',null,2);el.dataset.json=field.type==='json'?'1':''}}el.id='field-'+field.name;form.append(label,el)}}function payload(){{const value={{}};for(const f of contract.inputs){{const el=document.querySelector('#field-'+f.name);let v=el.value;if(el.dataset.json==='1'){{v=JSON.parse(v)}}value[f.name]=v}}return value}}function resize(){{const height=Math.ceil(document.documentElement.scrollHeight);window.parent?.postMessage({{source:'code-first-demo',type:'resize',height}},window.location.origin)}}function notify(type,data){{window.parent?.postMessage({{source:'code-first-demo',type,data}},window.location.origin);resize()}}new ResizeObserver(resize).observe(document.body);window.addEventListener('load',resize);setTimeout(resize,0);document.querySelector('#run').onclick=async()=>{{try{{out.textContent='运行中…';resize();const r=await fetch(executeUrl,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{inputs:payload()}})}});const data=await r.json();const result=data.data??data;out.textContent=JSON.stringify(result,null,2);notify('run',result)}}catch(e){{out.textContent='运行失败：'+e.message;notify('error',{{error:e.message}})}}}};document.querySelector('#send').onclick=async()=>{{const feedback=document.querySelector('#feedback').value.trim();if(!feedback)return;const r=await fetch(feedbackUrl,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{feedback}})}});const data=await r.json();const result=data.data??data;out.textContent=JSON.stringify(result,null,2);notify('feedback',result)}};</script></body></html>"""
    return f"""<!doctype html>
<html lang=\"zh-CN\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">
<title>代码项目试运行</title><style>
body{{font-family:ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,'PingFang SC';margin:0;background:#f5f7fb;color:#182230}}main{{max-width:820px;margin:32px auto;padding:0 16px}}section{{background:#fff;border:1px solid #e5e9f2;border-radius:14px;padding:20px;margin-bottom:16px;box-shadow:0 5px 18px #192a4010}}label{{display:block;font-weight:600;margin:14px 0 6px}}textarea,select,input{{box-sizing:border-box;width:100%;padding:10px;border:1px solid #cbd5e1;border-radius:8px;font:inherit}}textarea{{min-height:100px}}button{{border:0;border-radius:8px;background:#2563eb;color:#fff;padding:10px 16px;font:inherit;cursor:pointer}}button.secondary{{background:#475569;margin-left:8px}}pre{{white-space:pre-wrap;background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;min-height:40px}}small{{color:#64748b}}</style></head>
<body><main><section><h1 id=\"title\"></h1><p id=\"requirement\"></p><small>这是固定的试运行页面；修改需求和代码由主 DeepAgent 回到项目工作区处理。</small><div id=\"form\"></div><p><button id=\"run\">运行测试输入</button></p></section><section><h2>结果</h2><pre id=\"output\">尚未运行</pre></section><section><h2>反馈</h2><textarea id=\"feedback\" placeholder=\"例如：输出字段应增加 xxx，或这个结果不符合预期\"></textarea><p><button class=\"secondary\" id=\"send\">提交给 DeepAgent</button></p></section></main>
<script>const contract={escaped_contract},executeUrl={escaped_execute},feedbackUrl={escaped_feedback};const form=document.querySelector('#form'),out=document.querySelector('#output');document.querySelector('#title').textContent=contract.name;document.querySelector('#requirement').textContent=contract.requirement;for(const field of contract.inputs){{const label=document.createElement('label');label.textContent=field.label;let el;if(field.type==='select'){{el=document.createElement('select');for(const v of field.options||[]){{const o=document.createElement('option');o.value=v;o.textContent=v;el.appendChild(o)}}}}else{{el=document.createElement('textarea');el.value=JSON.stringify(contract.example_input[field.name]??'',null,2);el.dataset.json=field.type==='json'?'1':''}}el.id='field-'+field.name;form.append(label,el)}}function payload(){{const value={{}};for(const f of contract.inputs){{const el=document.querySelector('#field-'+f.name);let v=el.value;if(el.dataset.json==='1'){{v=JSON.parse(v)}}value[f.name]=v}}return value}}document.querySelector('#run').onclick=async()=>{{try{{out.textContent='运行中…';const r=await fetch(executeUrl,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{inputs:payload()}})}});const data=await r.json();out.textContent=JSON.stringify(data.data??data,null,2)}}catch(e){{out.textContent='运行失败：'+e.message}}}};document.querySelector('#send').onclick=async()=>{{const feedback=document.querySelector('#feedback').value.trim();if(!feedback)return;const r=await fetch(feedbackUrl,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{feedback}})}});const data=await r.json();out.textContent=JSON.stringify(data.data??data,null,2)}};</script></body></html>"""


def render_app_source(contract: ProjectContract) -> str:
    if contract.kind == "markdown_to_docx":
        return '''import json
import sys
from pathlib import Path
from docx import Document

def main(params):
    params = params.get("input", params) if isinstance(params, dict) else params
    text = params.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text 必须是非空 Markdown 文本")
    document = Document()
    for line in text.splitlines():
        content = line.strip()
        if not content:
            continue
        if content.startswith("# "):
            document.add_heading(content[2:].strip(), level=1)
        elif content.startswith("## "):
            document.add_heading(content[3:].strip(), level=2)
        elif content.startswith("- ") or content.startswith("* "):
            document.add_paragraph(content[2:].strip(), style="List Bullet")
        else:
            document.add_paragraph(content)
    output_dir = Path(str(params.get("__file_output_dir") or "outputs")).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = (output_dir / "converted.docx").resolve()
    document.save(output_path)
    return {"filename": output_path.name, "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "file_path": str(output_path), "paragraph_count": len(document.paragraphs)}

if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin)), ensure_ascii=False))
'''
    if contract.kind == "number_summary":
        return '''import json\nimport sys\n\ndef main(params):\n    params = params.get("input", params) if isinstance(params, dict) else params\n    raw_numbers = params.get("numbers")\n    if not isinstance(raw_numbers, list) or not raw_numbers:\n        raise ValueError("numbers 必须是非空数组")\n    numbers = [float(value) for value in raw_numbers]\n    operation = str(params.get("operation") or "sum")\n    operations = {"sum": sum(numbers), "average": sum(numbers) / len(numbers), "min": min(numbers), "max": max(numbers)}\n    if operation not in operations:\n        raise ValueError("operation 仅支持 sum、average、min、max")\n    return {"value": operations[operation], "count": len(numbers), "operation": operation}\n\nif __name__ == "__main__":\n    print(json.dumps(main(json.load(sys.stdin)), ensure_ascii=False))\n'''
    if contract.kind == "record_normalizer":
        return '''import json\nimport sys\n\ndef main(params):\n    params = params.get("input", params) if isinstance(params, dict) else params\n    records = params.get("records")\n    if not isinstance(records, list):\n        raise ValueError("records 必须是数组")\n    required_fields = params.get("required_fields") or []\n    if not isinstance(required_fields, list):\n        raise ValueError("required_fields 必须是数组")\n    items, missing_rows = [], []\n    for index, record in enumerate(records):\n        if not isinstance(record, dict):\n            missing_rows.append({"index": index, "missing": ["record"]})\n            continue\n        cleaned = {str(key): value.strip() if isinstance(value, str) else value for key, value in record.items()}\n        missing = [field for field in required_fields if not cleaned.get(field)]\n        if missing:\n            missing_rows.append({"index": index, "missing": missing})\n        else:\n            items.append(cleaned)\n    return {"items": items, "count": len(items), "missing_rows": missing_rows}\n\nif __name__ == "__main__":\n    print(json.dumps(main(json.load(sys.stdin)), ensure_ascii=False))\n'''
    return '''import json\nimport sys\n\ndef main(params):\n    params = params.get("input", params) if isinstance(params, dict) else params\n    text = params.get("text")\n    if not isinstance(text, str) or not text.strip():\n        raise ValueError("text 必须是非空文本")\n    lines = [line.strip() for line in text.splitlines() if line.strip()]\n    normalized = "\\n".join(lines)\n    return {"text": normalized, "line_count": len(lines), "character_count": len(normalized), "preview": normalized[:120]}\n\nif __name__ == "__main__":\n    print(json.dumps(main(json.load(sys.stdin)), ensure_ascii=False))\n'''


def render_test_source(contract: ProjectContract) -> str:
    if contract.kind == "markdown_to_docx":
        return '''from pathlib import Path
import unittest
from app import main

class AppTests(unittest.TestCase):
    def test_converts_markdown_to_docx(self):
        result = main({"text": "# 标题\\n\\n- 第一项"})
        self.assertEqual(result["filename"], "converted.docx")
        self.assertTrue(Path(result["file_path"]).read_bytes().startswith(b"PK"))
        self.assertNotIn("content_base64", result)
        self.assertGreaterEqual(result["paragraph_count"], 2)

if __name__ == "__main__":
    unittest.main()
'''
    if contract.kind == "number_summary":
        return '''import unittest\nfrom app import main\n\nclass AppTests(unittest.TestCase):\n    def test_average(self):\n        self.assertEqual(main({"numbers": [12, 18, 30], "operation": "average"}), {"value": 20.0, "count": 3, "operation": "average"})\n\nif __name__ == "__main__":\n    unittest.main()\n'''
    if contract.kind == "record_normalizer":
        return '''import unittest\nfrom app import main\n\nclass AppTests(unittest.TestCase):\n    def test_normalizes_and_reports_missing_rows(self):\n        result = main({"records": [{"name": " Alice ", "email": "A@EXAMPLE.COM"}, {"name": "", "email": ""}], "required_fields": ["name"]})\n        self.assertEqual(result["items"], [{"name": "Alice", "email": "A@EXAMPLE.COM"}])\n        self.assertEqual(result["missing_rows"], [{"index": 1, "missing": ["name"]}])\n\nif __name__ == "__main__":\n    unittest.main()\n'''
    return '''import unittest\nfrom app import main\n\nclass AppTests(unittest.TestCase):\n    def test_inspects_text(self):\n        result = main({"text": " 第一行 \\n\\n 第二行 "})\n        self.assertEqual(result["text"], "第一行\\n第二行")\n        self.assertEqual(result["line_count"], 2)\n\nif __name__ == "__main__":\n    unittest.main()\n'''


def _agents_instructions(contract: ProjectContract) -> str:
    file_output_rule = ""
    if contract.kind == "markdown_to_docx":
        file_output_rule = """
- 生成文件时必须写入 `params[\"__file_output_dir\"]`（该参数缺失时仅可使用项目内 `outputs/`），返回 `file_path`、`filename` 和 `mime_type`。
- 禁止把文件内容编码成 Base64、data URI、字节串或 JSON 大字段；平台会把受控路径登记为当前用户可下载的 URL。
"""
    return f"""# {contract.name}

这是一个可运行的最小代码项目。主功能是：{contract.requirement}

- 只修改 `app.py` 和 `tests/test_app.py`。
- `app.py` 必须保留 `main(params)`，并从标准输入读 JSON、向标准输出写 JSON。
- 每次改动后必须完成单测和验收样例 CLI 执行；未通过不得交给用户试运行。
- 修复时必须先阅读 `AGENTS.md`、`requirement.md`、`plan.md` 和 `feedback.md`，保留已确认行为，并使用最新一轮输入、输出或错误日志定位问题。
- 这个项目不调用业务工具、网络、向量数据库或外部服务。
{file_output_rule}"""


def _requirement_context(contract: ProjectContract) -> str:
    return f"""# 已确认需求\n\n{contract.requirement}\n\n## Code Contract\n\n- 输入：{json.dumps(contract.inputs, ensure_ascii=False)}\n- 验收样例：{json.dumps(contract.example_input, ensure_ascii=False)}\n- 输出：{contract.output_description}\n"""


def _plan_context(contract: ProjectContract) -> str:
    return f"""# 实现计划\n\n1. 读取 `AGENTS.md` 和已确认需求。\n2. 实现 `main(params)` 与 CLI JSON 入口。\n3. 编写单元测试。\n4. 运行单测和验收样例 `{json.dumps(contract.example_input, ensure_ascii=False)}`。\n5. 仅在系统验收成功后开放用户试运行。\n"""


def _run(command: list[str], workspace: Path, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, cwd=workspace, input=stdin, text=True, capture_output=True, timeout=MAX_RUNTIME_SECONDS, env={"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"}, check=False)
    except subprocess.TimeoutExpired as exc:
        raise CodeFirstProjectError(f"代码执行超时（>{MAX_RUNTIME_SECONDS} 秒）") from exc


def _process_output(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stdout or result.stderr or "").strip()[:12_000]


def _safe_file(workspace: Path, relative_path: str) -> Path:
    target = (workspace / relative_path).resolve()
    if workspace.resolve() not in target.parents and target != workspace.resolve():
        raise CodeFirstProjectError("非法工作区路径")
    return target


def _text(value: Any) -> str:
    return str(value or "").strip()


def _first_title(requirement: str) -> str:
    line = next((part.strip("#：: -") for part in requirement.splitlines() if part.strip()), "")
    return line[:50]
