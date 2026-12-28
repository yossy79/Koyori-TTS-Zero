# SPDX-License-Identifier: Apache-2.0
"""Host checks. Run after building zero-host."""

from pathlib import Path
import hashlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build import HOST
from flash import check_image
from render import render


class ZeroTests(unittest.TestCase):
    def test_reference(self):
        check_image()
        raw = render("こより^です。")
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "658d4083375a65947ed3bc7ac5ccc7306e5eb319975bdc8c2489dbab46d77578",
        )
        self.assertEqual(raw, render("koyori^desu."))
        self.assertEqual(raw, render("_ k o y+ o+ r^ i^ d e s u _", True))

    def test_phrases(self):
        self.assertEqual(
            render("キップヲカッテ、キューコーニノリマス。"),
            render("kippuokatte,kyuukooninorimasu."),
        )
        self.assertNotEqual(render("こよりです。"), render("こより^です。"))

    def test_limits(self):
        self.assertEqual(render("a"), render(" " * 510 + "a"))
        for data in (b"a" * 512, b"k", b"a\x00b", b"\xe3\x81", "漢字".encode(), b"..."):
            result = subprocess.run([HOST], input=data, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
