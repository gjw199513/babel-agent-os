"""Validate the built atlas against curated data and unchanged original sources."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote

SITE = Path(__file__).resolve().parents[1]
REPO = SITE.parents[1]


def validate() -> dict:
    errors = []
    bundle = (SITE / "atlas-data.js").read_text(encoding="utf-8")
    data = json.loads(bundle.split("window.ATLAS_DATA = ", 1)[1].removesuffix(";\n"))
    sources = {s["id"]: s for s in data["sources"]}
    patterns = {p["id"]: p for p in data["patterns"]}
    edge_ids = [e["id"] for e in data["links"]]
    axis_ids = {a["id"] for a in data["axes"]}
    topology_ids = {t["id"] for t in data["topologies"]}

    def check(ok, message):
        if not ok:
            errors.append(message)

    check(len(sources) == len(data["sources"]), "重复原文 ID")
    check(len(patterns) == len(data["patterns"]), "重复模式 ID")
    check(len(edge_ids) == len(set(edge_ids)), "重复关联 ID")
    for name, key in [("patterns.json", "patterns"), ("links.json", "links"), ("guides.json", "guides")]:
        curated = json.loads((SITE / "data" / name).read_text(encoding="utf-8"))
        if isinstance(curated, list):
            generated = {item["id"]: item for item in data[key]}
            check(set(generated) == {item["id"] for item in curated}, name + " 与生成文件的条目不一致")
            for item in curated:
                check(all(generated.get(item["id"], {}).get(k) == v for k, v in item.items()), name + ": " + item["id"] + " 修改后未重建")
        else:
            check(curated == data[key], name + " 修改后未重建")
    config = json.loads((SITE / "data/courses.json").read_text(encoding="utf-8"))
    check(all(data.get(k) == v for k, v in config.items()), "课程登记或坐标定义修改后未重建")
    for course in data["courses"]:
        expected = {str(p.relative_to(REPO)) for p in (REPO / course["path"]).glob("*.md") if re.match(course["include"], p.name)}
        actual = {s["path"] for s in data["sources"] if s["course"] == course["id"]}
        check(expected == actual, f'{course["id"]}: 正式正文收录范围不匹配')
    for source in sources.values():
        file = REPO / source["path"]
        check(file.is_file(), source["id"] + ": 原文件不存在")
        if not file.is_file():
            continue
        raw = file.read_text(encoding="utf-8")
        check(hashlib.sha256(raw.encode()).hexdigest() == source["sha256"], source["id"] + ": 原文已变更，请重建")
        check((SITE / unquote(source["href"])).resolve() == file.resolve(), source["id"] + ": Markdown 链接错误")
        check(source["markdown"] in raw, source["id"] + ": 阅读内容不是原文片段")
        check(source["markdown"].strip(), source["id"] + ": 空正文")
    for pattern in patterns.values():
        check(pattern["source"] in sources, pattern["id"] + ": 骨架来源不存在")
        check(pattern["axis"] in axis_ids | {"foundation"}, pattern["id"] + ": 功能轴无效")
        check(pattern["topology"] in topology_ids | {None}, pattern["id"] + ": 拓扑无效")
        for key in ["summary", "question", "decision", "artifact", "test"]:
            check(bool(pattern.get(key)), pattern["id"] + ": 缺少 " + key)
        for other in pattern["related"]:
            check(other in patterns, pattern["id"] + ": 关联模式失效 " + other)
        if pattern["kind"] == "pattern":
            coordinate_source = sources.get(pattern.get("coordinateSource", pattern["source"]))
            check(bool(pattern.get("coordinateAnchor")), pattern["id"] + ": 缺少落格证据")
            if coordinate_source:
                check(pattern["coordinateAnchor"] in coordinate_source["markdown"], pattern["id"] + ": 坐标证据不在原文")
                check(1 <= pattern.get("coordinateLine", 0) <= coordinate_source["lineCount"], pattern["id"] + ": 坐标定位超界")
        check(any(e["pattern"] == pattern["id"] for e in data["links"]), pattern["id"] + ": 主线文章没有实战关联")
    for edge in data["links"]:
        check(edge["pattern"] in patterns and edge["source"] in sources, edge["id"] + ": 失效引用")
        source = sources.get(edge["source"])
        if source:
            body = source["markdown"]
            check(edge["anchor"] in body, edge["id"] + ": 锚点缺失")
            check(edge["excerpt"] in body, edge["id"] + ": 摘录不是逐字原文")
            if edge["anchor"] in body:
                expected_line = source["lineOffset"] + body[:body.index(edge["anchor"])].count("\n") + 1
                check(edge["line"] == expected_line, edge["id"] + ": 行号不匹配")
    backbone = {p["source"] for p in patterns.values()}
    support = set(sources) - backbone
    mapped = {e["source"] for e in data["links"]}
    check(not support - mapped, "未映射正式文章: " + ", ".join(sorted(support - mapped)))
    for category in ["routes", "tensions", "crosscutting", "pending"]:
        for item in data["guides"][category]:
            for sid in item.get("sources", []):
                check(sid in sources, category + ": 原文引用失效 " + sid)
            for pid in item.get("patterns", []):
                check(pid in patterns, category + ": 模式引用失效 " + pid)
    report = {"status": "pass" if not errors else "fail", "formalArticles": len(sources),
              "backboneArticles": len(patterns), "mappedSupportingArticles": len(support & mapped),
              "relationships": len(edge_ids), "concretePatterns": sum(p["kind"] == "pattern" for p in patterns.values()),
              "excludedCourseExtras": sum(s["kind"] == "extra" for s in data["excluded"]),
              "excludedMetadataFiles": sum(s["kind"] == "metadata" for s in data["excluded"]),
              "sourceHashesVerified": len(sources), "errors": errors}
    (SITE / "validation").mkdir(exist_ok=True)
    (SITE / "validation/content-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)
    return report


if __name__ == "__main__":
    validate()
