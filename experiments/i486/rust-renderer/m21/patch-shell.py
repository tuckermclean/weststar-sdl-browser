from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
a='''        if kind!=2||r.body.len()>ASSET_LIMIT{return None;}
        // The copied Stele decoder'''
b='''        if kind!=2||r.body.len()>ASSET_LIMIT{return None;}
        let svg=r.header("content-type").map(|v|v.split(';').next().unwrap_or("").trim().eq_ignore_ascii_case("image/svg+xml")).unwrap_or(false)
            ||r.final_url.path().to_ascii_lowercase().ends_with(".svg");
        if svg&&std::env::var_os("M21_NO_SVG").is_none(){
            if r.body.len()>256*1024{eprintln!("M21 SVG REJECT source bytes={} {}",r.body.len(),r.final_url.as_str());return None;}
            self.scratch=r.body;
            return Some((0,0)); // encoded SVG sentinel; C checks/rasterizes
        }
        // The copied Stele decoder'''
assert s.count(a)==1;s=s.replace(a,b);p.write_text(s)
