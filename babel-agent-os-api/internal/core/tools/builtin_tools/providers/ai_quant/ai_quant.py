#!/usr/bin/env python
"""Deterministic backend surface for lesson 18 ``ai-quant-cli``.

The original project deliberately keeps financial judgement outside Python.
These tools therefore only validate contracts, preserve evidence references and
assemble a report.  PDF parsing and chart rendering can be supplied by an
isolated Worker without giving an Agent arbitrary process execution rights.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Type

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from internal.lib.helper import add_attribute


class FinancialsInput(BaseModel):
    financials: dict[str, Any] = Field(description="解析后的三张合并报表 JSON")
    findings: list[dict[str, Any]] = Field(default_factory=list, description="带 evidence 的研判结论")


class ReportInput(FinancialsInput):
    charts: list[dict[str, Any]] = Field(default_factory=list, description="图表产物清单")
    output_dir: str = Field(default="", description="受控 Worker 输出目录，可选")
    report_name: str = Field(default="quant-report.html", description="报告文件名")


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace(",", "").replace("，", "").strip()
    if not text or text in {"-", "—", "/"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _period_values(financials: dict[str, Any], statement: str, key: str) -> tuple[float | None, float | None]:
    row = (financials.get(statement) or {}).get(key)
    if isinstance(row, dict):
        return _number(row.get("期末")), _number(row.get("期初"))
    if isinstance(row, (list, tuple)):
        return (_number(row[0]) if row else None, _number(row[1]) if len(row) > 1 else None)
    return _number(row), None


def validate_financials_payload(financials: dict[str, Any], findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Validate the hard gates described by lesson 18 without model calls."""
    findings = findings or []
    balance = financials.get("balance_sheet") or financials.get("资产负债表") or {}
    assets = _number(balance.get("total_assets") or balance.get("资产合计") or balance.get("资产"))
    liabilities = _number(balance.get("total_liabilities") or balance.get("负债合计") or balance.get("负债"))
    equity = _number(balance.get("total_equity") or balance.get("所有者权益合计") or balance.get("所有者权益"))
    difference = None if assets is None or liabilities is None or equity is None else assets - liabilities - equity
    tolerance = float(financials.get("identity_tolerance", 1.0) or 1.0)
    identity_ok = difference is not None and abs(difference) <= tolerance
    evidence_errors: list[str] = []
    for index, finding in enumerate(findings):
        evidence = finding.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            evidence_errors.append(f"findings[{index}] 缺少 evidence")
            continue
        for item in evidence:
            if not isinstance(item, dict) or not item.get("statement") or not item.get("account") or not item.get("period"):
                evidence_errors.append(f"findings[{index}] evidence 必须包含 statement/account/period")
                break
    return {
        "schema_version": "ai_quant.financials.v1",
        "identity": {
            "assets": assets,
            "liabilities": liabilities,
            "equity": equity,
            "difference": difference,
            "tolerance": tolerance,
            "ok": identity_ok,
        },
        "findings": {"count": len(findings), "evidence_errors": evidence_errors, "ok": not evidence_errors},
        "ok": identity_ok and not evidence_errors,
        "failure_reasons": (["balance_identity_failed"] if not identity_ok else []) + (["finding_evidence_failed"] if evidence_errors else []),
    }


def _report_html(financials: dict[str, Any], findings: list[dict[str, Any]], charts: list[dict[str, Any]], validation: dict[str, Any]) -> str:
    company = html.escape(str(financials.get("company") or financials.get("公司") or "未命名公司"))
    period = html.escape(str(financials.get("period") or financials.get("报告期") or "未注明期间"))
    rows = []
    for finding in findings:
        title = html.escape(str(finding.get("title") or finding.get("conclusion") or "研判"))
        text = html.escape(str(finding.get("text") or finding.get("conclusion") or ""))
        rows.append(f"<li><strong>{title}</strong><p>{text}</p></li>")
    chart_rows = "".join(f"<li>{html.escape(str(item.get('name') or item.get('path') or 'chart'))}</li>" for item in charts)
    return """<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>AI Quant 投研报告</title>
<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:40px auto;color:#172033}section{margin:24px 0;padding:20px;border:1px solid #dbe3ef;border-radius:12px} .ok{color:#15803d}.bad{color:#b91c1c}</style>
<body><h1>AI Quant 投研报告</h1><p>%s · %s</p><section><h2>三表勾稽</h2><p class='%s'>%s</p><pre>%s</pre></section>
<section><h2>风险研判（证据绑定）</h2><ul>%s</ul></section><section><h2>图表产物</h2><ul>%s</ul></section></body></html>""" % (
        company, period, "ok" if validation.get("ok") else "bad", "通过" if validation.get("ok") else "未通过", html.escape(json.dumps(validation, ensure_ascii=False, indent=2)), "".join(rows) or "<li>暂无研判</li>", chart_rows or "<li>由 Python Worker 生成后挂载</li>")


def validate_financials(**kwargs: Any) -> dict[str, Any]:
    return validate_financials_payload(kwargs.get("financials") or {}, kwargs.get("findings") or [])


def build_quant_report_payload(**kwargs: Any) -> dict[str, Any]:
    financials = kwargs.get("financials") or {}
    findings = kwargs.get("findings") or []
    charts = kwargs.get("charts") or []
    validation = validate_financials_payload(financials, findings)
    if not validation["ok"]:
        return {"status": "blocked", "validation": validation, "artifacts": []}
    content = _report_html(financials, findings, charts, validation)
    artifacts: list[dict[str, Any]] = [{"name": kwargs.get("report_name") or "quant-report.html", "mime_type": "text/html", "content": content}]
    output_dir = str(kwargs.get("output_dir") or "").strip()
    if output_dir:
        path = Path(output_dir).resolve() / (kwargs.get("report_name") or "quant-report.html")
        root = Path(output_dir).resolve()
        if root not in path.parents:
            raise ValueError("output_dir 之外的路径被拒绝")
        root.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        artifacts[0]["path"] = str(path)
    return {"status": "succeeded", "validation": validation, "artifacts": artifacts, "run_context": {"worker": "python-financial-report", "llm_api_called": False}}


class ValidateFinancialsTool(BaseTool):
    name: str = "validate_financials"
    description: str = "校验三表恒等式和研判 evidence；失败时阻止报告编译。"
    args_schema: Type[BaseModel] = FinancialsInput

    def _run(self, financials: dict[str, Any], findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return validate_financials_payload(financials, findings or [])


class BuildQuantReportTool(BaseTool):
    name: str = "build_quant_report"
    description: str = "在硬门槛通过后汇编可下载 HTML 投研报告。"
    args_schema: Type[BaseModel] = ReportInput

    def _run(self, financials: dict[str, Any], findings: list[dict[str, Any]] | None = None, charts: list[dict[str, Any]] | None = None, output_dir: str = "", report_name: str = "quant-report.html") -> dict[str, Any]:
        return build_quant_report_payload(financials=financials, findings=findings or [], charts=charts or [], output_dir=output_dir, report_name=report_name)


@add_attribute("args_schema", FinancialsInput)
def validate_financials_factory(**kwargs: Any) -> BaseTool:
    return ValidateFinancialsTool()


@add_attribute("args_schema", ReportInput)
def build_quant_report_factory(**kwargs: Any) -> BaseTool:
    return BuildQuantReportTool()


# The builtin provider loader imports a function named exactly as the tool id.
validate_financials = validate_financials_factory
build_quant_report = build_quant_report_factory
