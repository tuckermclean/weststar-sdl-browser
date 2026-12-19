import tempfile, unittest
from pathlib import Path
from score import parse_trace, compare, normalized
class TraceTests(unittest.TestCase):
    def test_parse(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"log"
            p.write_text("other\nC02_NODE 61 646976 box 0 0 100 50\nC02_STYLE 61 display 626c6f636b\nC02_END 1\n")
            a=parse_trace(p)
            b=[dict(id="a",tag="div",mode="box",rect=[0,0,90,50],style={"display":"flex"},fragments=1)]
            result=compare(a,b)["nodes"][0]
            self.assertTrue(result["geometry_candidate"]);self.assertEqual(result["style_differences"][0]["property"],"display")
            self.assertFalse(compare(a+a,b)["nodes"])
            self.assertIsNone(normalized("width","100px"))
            p.write_text("C02_NODE 61 646976 box 0 0 100 50\n")
            with self.assertRaises(ValueError):parse_trace(p)
if __name__=="__main__":unittest.main()
