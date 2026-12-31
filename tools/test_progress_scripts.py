# -*- coding: utf-8 -*-
"""进度记录 / 画像脚本的行为测试（不需要第三方依赖）。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD = os.path.join(BASE, "tools", "record_diagnosis.py")
ANALYZE = os.path.join(BASE, "tools", "analyze_progress.py")


def run_script(script, *args):
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run([sys.executable, script] + list(args), capture_output=True,
                          timeout=60, env=env)
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    return proc.returncode, out, err


class ProgressScriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.progress = os.path.join(self.tmp.name, "progress.json")

    def tearDown(self):
        self.tmp.cleanup()

    def record(self, *args):
        return run_script(RECORD, "--user", "demo", "--file", self.progress, *args)

    def test_record_then_analyze(self):
        rc, out, err = self.record("--kp", "CH1-03", "--question", "KP-CH1-07",
                                   "--result", "wrong", "--error-type", "符号形式")
        self.assertEqual(rc, 0, out + err)
        with open(self.progress, encoding="utf-8") as fh:
            data = json.load(fh)
        history = data["users"]["demo"]["history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["kp"], "CH1-03")
        self.assertEqual(history[0]["question_id"], "KP-CH1-07")
        self.assertEqual(history[0]["error_type"], "符号形式")
        self.assertFalse(os.path.exists(self.progress + ".tmp"))
        rc, out, err = run_script(ANALYZE, "--user", "demo", "--file", self.progress, "--json")
        self.assertEqual(rc, 0, out + err)
        result = json.loads(out)
        self.assertEqual(result["history_count"], 1)
        self.assertEqual(result["weak_top5"][0][0], "CH1-03")

    def test_rejects_unknown_kp(self):
        rc, out, err = self.record("--kp", "BOGUS-99", "--result", "wrong",
                                   "--error-type", "概念性")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("不存在", out)
        self.assertFalse(os.path.exists(self.progress))

    def test_rejects_unknown_question(self):
        rc, out, err = self.record("--kp", "CH1-03", "--question", "KP-CH1-999",
                                   "--result", "wrong", "--error-type", "概念性")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("题目 ID", out)
        self.assertFalse(os.path.exists(self.progress))

    def test_accepts_unmatched_question(self):
        rc, out, err = self.record("--kp", "CH1-03", "--question", "未匹配", "--result", "correct")
        self.assertEqual(rc, 0, out + err)
        with open(self.progress, encoding="utf-8") as fh:
            history = json.load(fh)["users"]["demo"]["history"]
        self.assertEqual(history[0]["question_id"], "未匹配")
        self.assertIsNone(history[0]["error_type"])

    def test_warns_when_question_and_kp_disagree(self):
        rc, out, err = self.record("--kp", "CH1-01", "--question", "KP-CH1-07",
                                   "--result", "wrong", "--error-type", "概念性")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("warning:", out)

    def test_analyze_missing_file_is_friendly(self):
        rc, out, err = run_script(ANALYZE, "--user", "demo", "--file", self.progress)
        self.assertEqual(rc, 1)
        combined = out + err
        self.assertIn("进度文件不存在", combined)
        self.assertNotIn("Traceback", combined)

    def test_analyze_invalid_json_is_friendly(self):
        with open(self.progress, "w", encoding="utf-8") as fh:
            fh.write("{not valid json")
        rc, out, err = run_script(ANALYZE, "--user", "demo", "--file", self.progress)
        self.assertEqual(rc, 1)
        combined = out + err
        self.assertIn("无法读取进度文件", combined)
        self.assertNotIn("Traceback", combined)


if __name__ == "__main__":
    unittest.main()
