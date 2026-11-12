"""Frozen train / valid / test splits by shop (scripts/experiments/answer_path/make_splits.py)."""

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from scripts.experiments.answer_path import make_splits as ms


def _shop_counts() -> dict[str, int]:
    return {**{f"s{i:02}": 40 for i in range(7)}, **{f"l{i:02}": 118 for i in range(23)}}


class TestDraw(unittest.TestCase):
    def test_same_seed_same_parts_and_every_shop_once(self):
        a, b = ms.draw(_shop_counts(), 42), ms.draw(_shop_counts(), 42)
        self.assertEqual(a, b)
        shops = [s for p in ms.PARTS for s in a[p]]
        self.assertEqual(sorted(shops), sorted(_shop_counts()))

    def test_each_part_has_small_and_large_shops(self):
        parts = ms.draw(_shop_counts(), 43)
        for part in ("valid", "test"):
            self.assertEqual(sum(s.startswith("s") for s in parts[part]), 1)
            self.assertEqual(sum(s.startswith("l") for s in parts[part]), 3)

    def test_other_seed_other_parts(self):
        self.assertNotEqual(ms.draw(_shop_counts(), 42), ms.draw(_shop_counts(), 43))


class TestMaterialise(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "train"
        shops = [f"b{i}" for i in range(6)]
        qs = [{"id": f"q{i}", "business_id": shops[i % 6], "question": "?", "as_of_date": "2025-01-01"}
              for i in range(12)]
        (self.src / "data").mkdir(parents=True)
        for b in shops:
            (self.src / "data" / b).mkdir()
            _ = (self.src / "data" / b / "README.md").write_text(b, encoding="utf-8")
        ms._write_jsonl(self.src / "questions.jsonl", qs)
        ms._write_jsonl(self.src / "answers.jsonl", [{"id": q["id"], "type": "number", "answer": 1} for q in qs])
        _ = (self.src / "rulebook.md").write_text("# r", encoding="utf-8")
        self.manifest = {"seed": 7, "source_questions_sha256": ms._sha256(self.src / "questions.jsonl"),
                         "parts": {"train": ["b0", "b1", "b2", "b3"], "valid": ["b4"], "test": ["b5"]}}
        self.addCleanup(self._unlock)

    def _unlock(self):
        for p in self.root.rglob("*"):
            if p.is_file():
                os.chmod(p, stat.S_IWRITE | stat.S_IREAD)

    def test_folders_hold_only_their_shops_and_are_read_only(self):
        out = self.root / "splits"
        summary = ms.materialise(self.manifest, self.src, out)
        test = out / "seed7" / "test"
        self.assertEqual(summary["test"]["questions"], 2)
        self.assertEqual(sorted(p.name for p in (test / "data").iterdir()), ["b5"])
        ids = [json.loads(line)["id"] for line in (test / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(ids, ["q5", "q11"])
        self.assertTrue((test / "rulebook.md").exists())
        self.assertFalse(os.access(test / "questions.jsonl", os.W_OK))

    def test_rerun_checks_the_lock(self):
        out = self.root / "splits"
        _ = ms.materialise(self.manifest, self.src, out)
        _ = ms.materialise(self.manifest, self.src, out)              # unchanged: passes
        q = out / "seed7" / "valid" / "questions.jsonl"
        os.chmod(q, stat.S_IWRITE | stat.S_IREAD)
        _ = q.write_text("tampered\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            _ = ms.materialise(self.manifest, self.src, out)

    def test_a_shop_in_two_parts_is_refused(self):
        bad = {**self.manifest, "parts": {**self.manifest["parts"], "test": ["b5", "b0"]}}
        with self.assertRaises(SystemExit):
            _ = ms.materialise(bad, self.src, self.root / "splits")


if __name__ == "__main__":
    unittest.main()
