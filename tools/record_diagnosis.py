# -*- coding: utf-8 -*-
"""固化脚本：向 student_progress.json 追加一条诊断记录（按 user_id 分桶，append-only）。

用法：
  python record_diagnosis.py --user <user_id> [--name <姓名>] --kp CH1-03 \
         [--question KP-CH1-07] --result wrong --error-type 符号形式
  python record_diagnosis.py ... --file <进度文件路径>

字段说明：
  --user       用户唯一标识（学号/姓名拼音/平台注入的ID），必填
  --name       用户显示名（可选，首次可填）
  --kp         知识大点ID（如 CH1-03），必填，必须是知识库中存在的 ID
  --question   题目ID（如 KP-CH1-07；未匹配时省略或填 "未匹配"），可选，必须存在于 topic_map.md
  --result     判定结果：wrong / correct，必填
  --error-type 错误大类（见 SKILL.md 步骤3）：概念性/方法性/符号形式/计算粗心/其他。
               答错时建议显式指定；缺省时记为「其他」（不参与错误聚类）并打印警告；答对时留空。
  --file       进度文件路径，默认仓库根目录的 student_progress.json

写入前会校验 --kp / --question 是否存在于知识库，避免编造的 ID 污染画像；
写入采用临时文件 + os.replace，避免中途失败损坏已有的进度文件。

作用：正确率不在本文件维护，读取时按 history 现算。
"""
import argparse
import datetime
import json
import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(BASE, "student_progress.json")


def load_valid_ids():
    """Return (knowledge-point IDs, question_id -> knowledge-point ID)."""
    kd_path = os.path.join(BASE, "knowledge_dependency.md")
    with open(kd_path, encoding="utf-8") as fh:
        kd = fh.read()
    kps = set(re.findall(r"^\|\s*(CH\d+-\d\d)\s*\|", kd, re.M))
    questions = {}
    tm_path = os.path.join(BASE, "topic_map.md")
    if os.path.isfile(tm_path):
        with open(tm_path, encoding="utf-8") as fh:
            tm = fh.read()
        pattern = r"^\|\s*(KP-CH\d+-[A\d]+)\s*\|\s*(CH\d+-\d\d)\s*\|\s*$"
        for qid, kp in re.findall(pattern, tm, re.M):
            questions[qid] = kp
    return kps, questions


def _atomic_write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--name", default=None)
    ap.add_argument("--kp", required=True)
    ap.add_argument("--question", default=None)
    ap.add_argument("--result", required=True, choices=["wrong", "correct"])
    ap.add_argument("--error-type", default=None,
                    choices=["概念性", "方法性", "符号形式", "计算粗心", "其他"])
    ap.add_argument("--file", default=None, help="进度文件路径，默认 student_progress.json")
    args = ap.parse_args()

    path = args.file or PATH
    user = args.user.strip()
    if not user:
        print("error: --user 不能为空")
        return 1

    valid_kps, questions = load_valid_ids()
    if args.kp not in valid_kps:
        print(f"error: 知识大点 ID '{args.kp}' 不存在；请使用 knowledge_dependency.md 中的 CHx-NN ID（如 CH1-03）")
        return 1
    question = args.question
    if question in (None, "", "未匹配"):
        question = "未匹配"
    elif question not in questions:
        print(f"error: 题目 ID '{question}' 不存在；可省略、填 '未匹配'，或使用 topic_map.md 中列出的题目 ID（如 KP-CH1-07）")
        return 1
    elif questions[question] != args.kp:
        print(f"warning: 题目 {question} 在 topic_map.md 中归属 {questions[question]}，与 --kp {args.kp} 不一致，请确认知识点归因")

    # 错误大类：答错时显式指定；缺省记为「其他」并警告；答对时置空
    et = args.error_type
    if args.result == "wrong" and et is None:
        print("warning: --result wrong 但未指定 --error-type，已记为「其他」（不参与错误聚类），建议显式指定")
        et = "其他"
    elif args.result == "correct":
        et = None

    data = {}
    if os.path.exists(path) and os.path.getsize(path) > 0:
        try:
            with open(path, encoding="utf-8-sig") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as e:
            print(f"error: 读取进度文件失败: {path}: {e}")
            return 1
        if not isinstance(data, dict):
            print(f"error: 进度文件格式无效（顶层应为对象）: {path}")
            return 1
    data.setdefault("schema_version", "2.0")
    users = data.setdefault("users", {})
    if not isinstance(users, dict):
        print(f"error: 进度文件中的 users 字段格式无效: {path}")
        return 1
    u = users.setdefault(user, {"name": args.name or user, "history": []})
    if not isinstance(u, dict):
        print(f"error: 进度文件中的用户记录格式无效: {user}")
        return 1
    if args.name:
        u["name"] = args.name
    history = u.setdefault("history", [])
    if not isinstance(history, list):
        print(f"error: 进度文件中的 history 字段格式无效: {user}")
        return 1
    history.append({
        "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "question_id": question,
        "kp": args.kp,
        "result": args.result,
        "error_type": et,
    })
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        _atomic_write_json(path, data)
    except OSError as e:
        print(f"error: 写入进度文件失败: {path}: {e}")
        return 1
    print(f"已记录: user={user} kp={args.kp} result={args.result} 大类={et}  (共 {len(history)} 条)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
