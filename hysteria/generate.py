#!/usr/bin/env python3
"""
生成 hysteria/rule.acl
用法：python hysteria/generate.py
"""

import yaml
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
RULES_FILE = SCRIPT_DIR / "rules.yaml"
OUTPUT_FILE = SCRIPT_DIR / "rule.acl"


def render_group(group: dict, lines: list, parent_name: str = "") -> int:
    """递归渲染 group 或 subgroup，返回写入的规则条数。"""
    count = 0
    name = group["name"]
    section = f"{parent_name} / {name}" if parent_name else name

    if "subgroups" in group:
        lines.append(f"# --- {name} ---")
        for sg in group["subgroups"]:
            count += render_group(sg, lines, parent_name=name)
    else:
        lines.append(f"# {section}")
        action = group["action"]
        rule_type = group["type"]
        entries = group.get("entries", [])
        # 自动去重，保留原始顺序
        seen = set()
        for entry in entries:
            if entry not in seen:
                seen.add(entry)
                lines.append(f"{action}({rule_type}:{entry})")
                count += 1
        lines.append("")

    return count


def generate():
    with open(RULES_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    lines = []

    # Header
    lines.append(data["header"].rstrip())
    lines.append("")

    # Base rules
    lines.append("# --- 基础过滤 ---")
    for rule in data["base"]:
        lines.append(rule)
    lines.append("")

    # Groups
    total_rules = 0
    for group in data["groups"]:
        total_rules += render_group(group, lines)

    # Footer
    for line in data["footer"]:
        lines.append(line)
    lines.append("")  # 末尾换行

    OUTPUT_FILE.write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ 生成完成：{OUTPUT_FILE}")
    print(f"   共 {total_rules} 条 suffix/geoip 规则")


if __name__ == "__main__":
    generate()
