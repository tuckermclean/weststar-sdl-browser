"""Unit tests of trace validation, not synthetic experiment evidence."""
import unittest
from copy import deepcopy
from score import trace_ok,signature,complete_trace,resource_failure,probe_ok

def trace():
    phases=["start","input","html_parse","dom_ownership","setup","css_collect","css_fetch","css_parse","css_parse_done",
            "cascade","cascade_done","author_release","css_release","layout","layout_done","layout_release"]
    sig=[(p,-1,-1) for p in phases]
    for f in range(9):
        sig.append(("frame_start",f,-1))
        if f==0:
            sig.extend((p,f,band) for band in (0,128,256,384) for p in ("surface","paint","pixels","band_release"))
        sig.append(("idle",f,-1))
    sig.extend([("cleanup",-1,-1),("done",-1,-1)])
    entries=[dict(seq=i,phase=p,frame=f,band=b,pid=17) for i,(p,f,b) in enumerate(sig,1)]
    samples=[dict(e,ms=e["seq"],rss_kib=1000,anon_kib=500,available_kib=100,hwm_kib=1100,
                  minor_faults=e["seq"],major_faults=0,user_ms=0,sys_ms=0) for e in entries]
    return dict(enters=entries,samples=samples,result=dict(pid=17))
class Check(unittest.TestCase):
    def test_complete(self):
        r=trace();self.assertTrue(complete_trace(r));self.assertTrue(trace_ok(r,"sample",signature(r),True))
        r["samples"]=[];self.assertTrue(trace_ok(r,"mark",signature(r),True))
        r["enters"]=[];self.assertTrue(trace_ok(r,"control",None,True))
    def test_timeout_prefix(self):
        r=trace();expected=signature(r)
        r["enters"]=r["enters"][:10];r["samples"]=r["samples"][:10]
        self.assertTrue(trace_ok(r,"sample",expected,False))
        r["samples"].pop();self.assertTrue(trace_ok(r,"sample",expected,False))
        r["samples"].pop();self.assertFalse(trace_ok(r,"sample",expected,False))
    def test_reject_wrong_pid_and_nonprefix(self):
        r=trace();expected=signature(r);r["enters"][0]["pid"]=999
        self.assertFalse(trace_ok(r,"sample",expected,True))
        r=trace();r["enters"][3]["phase"]="other"
        self.assertFalse(trace_ok(r,"sample",expected,True))
    def test_reject_bad_counters(self):
        r=trace();r["samples"][1]["minor_faults"]=0
        self.assertFalse(trace_ok(r,"sample",signature(r),True))
    def test_resource_failure(self):
        r=dict(start={"variant":"weststar-sample"},result=dict(variant="weststar-sample",case="wikipedia-486",
               expected_frames=9,frames=0,timeout=1),frames=[])
        self.assertTrue(resource_failure(r,"weststar-sample","wikipedia-486",{},10))
        self.assertFalse(resource_failure(r,"weststar-sample","wikipedia-486",{},12))
        self.assertFalse(resource_failure(r,"weststar-sample","blank",{},10))
        r["result"]["timeout"]=0
        self.assertFalse(resource_failure(r,"weststar-sample","wikipedia-486",{},10))

if __name__=="__main__":unittest.main()
