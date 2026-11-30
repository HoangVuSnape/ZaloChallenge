"""Frozen train / valid / test splits by question, stratified by type (answer_path/make_type_splits.py)."""

import json
import os
import stat
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from scripts.experiments.answer_path import make_splits as ms
from scripts.experiments.answer_path import make_type_splits as mt

COUNTS = {"number": 1884, "percent": 578, "boolean": 23, "table": 19, "tiny": 8}


def _answers() -> list[dict]:
    return [{"id": f"{t}{i:04}", "type": t} for t, n in COUNTS.items() for i in range(n)]


class TestQuotas(unittest.TestCase):
    def test_share_with_a_floor_for_rare_types_and_train_keeps_its_minimum(self):
        plan = mt.quotas(COUNTS)
        self.assertEqual((plan["test"]["number"], plan["valid"]["number"]), (283, 283))
        self.assertEqual((plan["test"]["table"], plan["valid"]["table"]), (5, 5))      # 15% of 19 is 3
        # 8 questions, train keeps 5: valid gives back first
        self.assertEqual((plan["test"]["tiny"], plan["valid"]["tiny"]), (3, 0))

    def test_overrides_win_and_impossible_quotas_stop(self):
        plan = mt.quotas(COUNTS, overrides={"test": {"table": 8}})
        self.assertEqual((plan["test"]["table"], plan["valid"]["table"]), (8, 5))
        plan = mt.quotas(COUNTS, overrides={"test": {"table": 12}})
        self.assertEqual(plan["valid"]["table"], 2)                                     # 19 - 12 - 5 train
        with self.assertRaises(SystemExit):
            _ = mt.quotas(COUNTS, overrides={"test": {"table": 15}, "valid": {"table": 5}})
        with self.assertRaises(SystemExit):
            _ = mt.quotas(COUNTS, overrides={"test": {"nope": 1}})


class TestDraw(unittest.TestCase):
    def test_every_question_once_with_the_planned_counts_and_seed_fixed(self):
        answers, plan = _answers(), mt.quotas(COUNTS)
        parts = mt.draw(answers, plan, 42)
        self.assertEqual(parts, mt.draw(answers, plan, 42))
        self.assertNotEqual(parts, mt.draw(answers, plan, 43))
        ids = [i for p in ms.PARTS for i in parts[p]]
        self.assertEqual(sorted(ids), sorted(a["id"] for a in answers))
        types = {a["id"]: a["type"] for a in answers}
        for part in ("test", "valid"):
            self.assertEqual(dict(Counter(types[i] for i in parts[part])), {t: n for t, n in plan[part].items() if n})


class TestMaterialise(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "train"
        shops = ["b0", "b1", "b2"]
        types = ["number"] * 24 + ["table"] * 6
        qs = [{"id": f"q{i:02}", "business_id": shops[i % 3], "question": "?", "as_of_date": "2025-01-01"}
              for i in range(len(types))]
        (self.src / "data").mkdir(parents=True)
        for b in shops:
            (self.src / "data" / b).mkdir()
            _ = (self.src / "data" / b / "README.md").write_text(b, encoding="utf-8")
        ms._write_jsonl(self.src / "questions.jsonl", qs)
        ms._write_jsonl(self.src / "answers.jsonl",
                        [{"id": q["id"], "type": t, "answer": 1} for q, t in zip(qs, types, strict=True)])
        _ = (self.src / "rulebook.md").write_text("# r", encoding="utf-8")
        patcher = mock.patch.object(mt, "TYPE_MANIFEST_DIR", self.root / "manifests")
        _ = patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._unlock)
        self.plan = mt.quotas({"number": 24, "table": 6}, min_per_type=2, min_train=2)

    def _unlock(self):
        for p in self.root.rglob("*"):
            if p.is_file():
                os.chmod(p, stat.S_IWRITE | stat.S_IREAD)

    def test_manifest_is_locked_and_parts_are_read_only_split_folders(self):
        manifest = mt.manifest_for(7, self.src, self.plan, {})
        self.assertEqual(mt.manifest_for(7, self.src, self.plan, {}), manifest)       # read back, not redrawn
        with self.assertRaises(SystemExit):                                             # other quotas, same seed
            _ = mt.manifest_for(7, self.src, mt.quotas({"number": 24, "table": 6}), {})
        out = self.root / "splits"
        summary = mt.materialise(manifest, self.src, out)
        self.assertEqual(summary["test"]["answer_types"], {"number": 4, "table": 2})
        test = out / "seed7" / "test"
        shops = {json.loads(line)["business_id"]
                 for line in (test / "questions.jsonl").read_text(encoding="utf-8").splitlines()}
        self.assertEqual(sorted(p.name for p in (test / "data").iterdir()), sorted(shops))
        self.assertTrue((test / "rulebook.md").exists())
        self.assertFalse(os.access(test / "answers.jsonl", os.W_OK))
        _ = mt.materialise(manifest, self.src, out)                                     # unchanged: passes
        q = out / "seed7" / "valid" / "questions.jsonl"
        os.chmod(q, stat.S_IWRITE | stat.S_IREAD)
        _ = q.write_text("tampered\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            _ = mt.materialise(manifest, self.src, out)


if __name__ == "__main__":
    unittest.main()
