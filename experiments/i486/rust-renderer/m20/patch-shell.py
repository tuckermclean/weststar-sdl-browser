from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(s.count(a),a)
 s=s.replace(a,b)
rep('const DOC_LIMIT: usize = 1024*1024;', '''const DOC_LIMIT: usize = 4*1024*1024;
fn doc_budget()->usize {
    std::env::var("M20_DOC_BUDGET_KIB").ok().and_then(|s|s.parse::<usize>().ok())
        .map(|k|k.clamp(1024,8192)*1024).unwrap_or(DOC_LIMIT)
}''')
rep('const CSS_LIMIT: usize = 512*1024;', 'const CSS_LIMIT: usize = 4*1024*1024;\nconst CSS_SINGLE_LIMIT: usize=2*1024*1024;')
rep('    // Experiment only. No unconditional memory increase on 486.','    // Bounds are upper limits, not allocations. Explicit low-memory mode\n    // remains available; oversized real documents may still exceed target RAM.')
rep('k.clamp(512,2048)*1024','k.clamp(512,4096)*1024')
rep('            if r.body.len()>budget||self.css_bytes+r.body.len()>budget', '            if r.body.len()>CSS_SINGLE_LIMIT{eprintln!("M20 CSS REJECT single-sheet bytes={} max={} {}",r.body.len(),CSS_SINGLE_LIMIT,name);return None;}\n            if r.body.len()>budget||self.css_bytes+r.body.len()>budget')
rep('        if r.status/100!=2||r.body.len()>DOC_LIMIT{return Err(format!("document rejected: status={} bytes={}",r.status,r.body.len()));}', '''        if r.status/100!=2{return Err(format!("document rejected: HTTP status={}",r.status));}
        let budget=doc_budget();
        if r.body.len()>budget{return Err(format!("document rejected: size={} exceeds HTML budget={} bytes (HTTP {})",r.body.len(),budget,r.status));}''')
rep('        if body.len()>DOC_LIMIT{return Err("UTF-8 document exceeds limit".into());}', '        if body.len()>budget{return Err(format!("decoded UTF-8 document size={} exceeds HTML budget={} bytes",body.len(),budget));}')
p.write_text(s)
