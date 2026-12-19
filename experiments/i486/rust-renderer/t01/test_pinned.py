"""No-network unit checks for the official Zen source adapter."""
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

m = runpy.run_path(str(Path(__file__).with_name("snapshot-pinned.py")))
ZenSource, REVISION = m["ZenSource"], m["REVISION"]


class TestPinned(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "213").mkdir()
        (self.root / "213/213.css").write_bytes(b"body{}")
        (self.root / "213/water.png").write_bytes(b"\x89PNG")
        (self.root / "index.php").write_text("<?php echo 'not an asset';")
        self.network = Mock(return_value=(b"remote", "https://en.wikipedia.org/", "text/html"))
        with patch("subprocess.check_output", return_value=REVISION):
            self.source = ZenSource(self.root, self.network)

    def test_static_css_and_asset(self):
        self.assertEqual(self.source.fetch("https://csszengarden.com/213/213.css?v=1"),
                         (b"body{}", "https://csszengarden.com/213/213.css?v=1", "text/css"))
        self.assertEqual(self.source.fetch("https://www.csszengarden.com/213/water.png")[0], b"\x89PNG")
        self.network.assert_not_called()

    def test_reject_missing_oversized_active_and_traversal(self):
        for url in ("/213/missing.png", "/index.php", "/%2e%2e/private.png", "/999/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.source.fetch("https://csszengarden.com"+url)
        with self.assertRaises(ValueError):
            self.source.fetch("https://csszengarden.com/213/213.css", limit=1)
        self.network.assert_not_called()

    def test_validated_php_page(self):
        valid = b'<div id="zen-intro"></div><link href="/213/213.css">'
        with patch("subprocess.run", return_value=Mock(stdout=valid)):
            self.assertEqual(self.source.fetch("https://csszengarden.com/213/")[0], valid)
        with patch("subprocess.run", return_value=Mock(stdout=b"wrong design")):
            with self.assertRaises(ValueError):
                self.source.fetch("https://csszengarden.com/213/")
        self.network.assert_not_called()

    def test_external_delegation_and_revision(self):
        self.assertEqual(self.source.fetch("https://en.wikipedia.org/")[0], b"remote")
        self.network.assert_called_once()
        with patch("subprocess.check_output", return_value="wrong"):
            with self.assertRaises(ValueError):
                ZenSource(self.root, self.network)


if __name__ == "__main__":
    unittest.main()
