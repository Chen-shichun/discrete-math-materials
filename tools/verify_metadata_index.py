# -*- coding: utf-8 -*-
"""校验知识库元数据索引是否与当前公开文件一致。"""
import os
import re
import openpyxl

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(BASE, "知识库元数据索引.xlsx")
EXCLUDED_DIRS = {".tmp", ".dumate", ".git", "__pycache__"}
EXCLUDED_FILES = {
    "知识库元数据索引.xlsx",
    "student_progress.json",
    "tools/test_report.txt",
    "tools/fig_audit.txt",
}


def classify(rel):
    ext = rel.rsplit(".", 1)[-1].lower() if "." in rel else "other"
    if rel.startswith("知识点/") and rel.endswith(".md"):
        return "知识点", "md"
    if rel.startswith("习题库/") and rel.endswith(".xlsx"):
        return "习题库", "xlsx"
    if rel.startswith("配套素材/") and rel.endswith(".docx"):
        return "考点与易错点", "docx"
    if rel.startswith("图形题配套包/") and rel.endswith(".md"):
        return "图形题说明", "md"
    if rel.startswith("图形题配套包/") and rel.endswith(".png"):
        return "图形题图片", "png"
    if rel.endswith("error_points_kb.md"):
        return "易错点库", "md"
    if rel.endswith("knowledge_dependency.md"):
        return "依赖表", "md"
    if rel.endswith("topic_map.md"):
        return "映射表", "md"
    if rel.endswith("考点分布.md"):
        return "考点蓝图", "md"
    if rel.endswith("高频考点清单.md"):
        return "高频考点", "md"
    if rel.endswith("题型归类映射表.md"):
        return "题型映射", "md"
    if rel == "README.md":
        return "说明文档", "md"
    if rel.startswith("tools/"):
        return "维护脚本", ext
    if rel.startswith("skills/") and rel.endswith("SKILL.md"):
        return "技能定义", "md"
    return "其他", "other"


def expected_rows():
    rows = []
    for dirpath, dirnames, filenames in os.walk(BASE):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for filename in filenames:
            rel = os.path.relpath(os.path.join(dirpath, filename), BASE).replace("\\", "/")
            if rel.startswith(".") or rel in EXCLUDED_FILES:
                continue
            category, ext = classify(rel)
            match = re.search(r"第(\d)章", rel)
            chapter = f"第{match.group(1)}章" if match else "全局"
            rows.append((rel, category, chapter, ext, "完整"))
    return sorted(rows, key=lambda row: (row[1], row[0]))


def indexed_rows():
    workbook = openpyxl.load_workbook(INDEX, data_only=True, read_only=True)
    sheet = workbook["知识库索引"]
    rows = [
        tuple(sheet.cell(row, column).value for column in range(2, 7))
        for row in range(2, sheet.max_row + 1)
    ]
    workbook.close()
    return sorted(rows, key=lambda row: (row[1], row[0]))


expected = expected_rows()
actual = indexed_rows()
if expected != actual:
    expected_paths = {row[0] for row in expected}
    actual_paths = {row[0] for row in actual}
    print("索引缺少:", sorted(expected_paths - actual_paths))
    print("索引多出:", sorted(actual_paths - expected_paths))
    raise SystemExit(1)

print(f"元数据索引有效，共 {len(actual)} 项资产")
