"""Fast tests of corpus filtering and stripped ELF accounting, without upstream downloads."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent

class LocalTests(unittest.TestCase):
    def test_corpus_and_size(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            for case in ("wikipedia-486", "zen-214"):
                d = r / "source" / case
                d.mkdir(parents=True)
                (d / "manifest.json").write_text(json.dumps({"status": "ready"}))
                (d / "index.html").write_text("<html>page</html>")
                (d / "sheet-01.css").write_text("p{color:black}")
                (d / "asset-1.png").write_bytes(b"png")
                (d / "asset-1.png.bgra").write_bytes(b"must-not-serve")
            subprocess.run(["python3", str(HERE/"corpus.py"), str(r/"source"), str(r/"corpus"), str(r/"results")], check=True)
            for case in ("wikipedia-486", "zen-214"):
                self.assertFalse(list((r/"corpus"/case).glob("*.bgra")))
                self.assertEqual((r/"corpus"/case/"asset-1.png").read_bytes(), b"png")
            self.assertEqual(len(json.loads((r/"results"/"corpus.json").read_text())), 5)
            b = r/"install"/"bin"
            b.mkdir(parents=True)
            shutil.copyfile("/bin/true", b/"dillo")
            shutil.copyfile("/bin/true", b/"dilloc")
            subprocess.run(["python3", str(HERE/"size.py"), str(b.parent), str(r/"size.json")], check=True)
            m = json.loads((r/"size.json").read_text())
            self.assertEqual(m["browser_elf_bytes"], 2*(b/"dillo").stat().st_size)
            self.assertGreater(m["elf_closure_bytes"], m["browser_elf_bytes"])

if __name__ == "__main__":
    unittest.main()
