"""weights_sha256 must give the same digest on Windows (dev) and Linux (image).

Regression: sorting Path objects is case-insensitive on Windows and case-sensitive on Linux, so a
folder with LICENSE / README.md / config.json hashed differently in the image and the start-up
check refused to run.
"""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from datamate.engines.manifest import weights_sha256


class WeightsSha256Test(unittest.TestCase):
    def test_order_is_case_sensitive_posix_string_order(self) -> None:
        files = {"config.json": b"c", "LICENSE": b"l", "README.md": b"r", "sub/a.bin": b"a", ".gitattributes": b"g"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(data)
            expected = hashlib.sha256()
            for name in sorted(files):          # plain str order: '.', 'L', 'R', 'c', 's'
                expected.update(name.encode("utf-8") + b"\0" + files[name])
            self.assertEqual(weights_sha256(root), expected.hexdigest())


if __name__ == "__main__":
    unittest.main()
