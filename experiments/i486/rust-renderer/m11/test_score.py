import unittest
from copy import deepcopy
from score import profile_check,CSS_POINTS,ALL_SITE_POINTS
def specimen(compact):
    r=dict(checkpoints=[],headers=[],sites=[])
    for ph in ALL_SITE_POINTS:
        origins=[dict(origin=str(i),live=1000 if i==0 else 0,usable=1000 if i==0 else 0,count=10 if i==0 else 0) for i in range(13)]
        r["checkpoints"].append(dict(phase=ph,origins=origins,live=1000,usable=1000,count=10,errors=0,dropped=0,site_dropped=0,zero_reallocs=0))
        r["headers"].append(dict(phase=ph,compact=compact,errors=0,compounds=5,classes=2,attrs=1,pseudos=1,
            ptr_size=20,lens_size=28,attr_size=28,pseudo_size=28,eager=520,populated=152,singleton=104 if compact else 0,actual=256 if compact else 520))
        r["sites"].append(dict(phase=ph,origin="0",pc="1000",live=1000,usable=1000,count=10))
    return r
class ScoreTests(unittest.TestCase):
    def test_valid(self):
        for c in (0,1):self.assertTrue(profile_check(specimen(c),c))
    def test_header(self):
        r=specimen(1);r["headers"][1]["actual"]+=1
        self.assertFalse(profile_check(r,1))
    def test_site(self):
        r=specimen(0);r["sites"][1]["live"]-=1
        self.assertFalse(profile_check(r,0))
    def test_origin(self):
        r=specimen(0);r["checkpoints"][2]["origins"][0]["live"]-=1
        self.assertFalse(profile_check(r,0))
    def test_missing(self):
        r=specimen(1);r["headers"].pop()
        self.assertFalse(profile_check(r,1))
if __name__=="__main__":unittest.main()
