#!/usr/bin/env python3
"""Isolate upstream Cargo workspaces, log actual closure, patch only ABI/atomics."""
import argparse, json, pathlib, re, shutil, tomllib, os
p=argparse.ArgumentParser()
p.add_argument("root",type=pathlib.Path)
p.add_argument("mode",choices=("parser","cascade"))
p.add_argument("evidence",type=pathlib.Path)
args=p.parse_args()
root=args.root.resolve();ev=args.evidence.resolve();here=pathlib.Path(__file__).resolve().parent
ev.mkdir(parents=True,exist_ok=True)
def manifest(d):return tomllib.loads((d/"Cargo.toml").read_text())
def deps(d, include_optional=True):
    m=manifest(d)
    tables=[m.get("dependencies",{}),m.get("build-dependencies",{})]
    # Preserve target-specific path dependencies in the potential closure.
    for target in m.get("target",{}).values():
        tables.extend([target.get("dependencies",{}),target.get("build-dependencies",{})])
    for tab in tables:
        for name, spec in tab.items():
            if isinstance(spec,dict) and "path" in spec and (include_optional or not spec.get("optional",False)):
                yield name,(d/spec["path"]).resolve()
def closure(start):
    seen=set();todo=list(start);edges=[]
    while todo:
        d=todo.pop()
        if d in seen:continue
        seen.add(d)
        for name,x in deps(d):edges.append((str(d.relative_to(root)),name,str(x.relative_to(root))));todo.append(x)
    return seen,sorted(edges)
def audit():
    all_roots=[root/"rust"/name for name in ("html5","html-parser","css","layout","layout-build","layout-inline","paint","render","engine")]
    rows={}
    for d in all_roots:
        cs,edges=closure([d])
        rows[d.name]={"count":len(cs),"crates":sorted(str(x.relative_to(root)) for x in cs),"edges":edges}
    (ev/"upstream-closure.json").write_text(json.dumps(rows,indent=2))
    for name,v in rows.items():
        heavy=[x for x in v["crates"] if x in ("rust/cairo","rust/text","rust/glib","rust/js-engine","rust/net","rust/gtk","rust/image","rust/video")]
        print("S01_CLOSURE",name,v["count"],",".join(heavy))
if args.mode=="cascade":audit()
direct=["html5"] if args.mode=="parser" else ["html-parser","dom","css","css-media"]
seen,edges=closure([root/"rust"/x for x in direct])
blocked={"rust/cairo","rust/text","rust/font","rust/gtk","rust/js-engine","rust/js-runtime","rust/video","rust/audio-helper","rust/net","rust/http","rust/engine","rust/paint","rust/webgl","rust/webgpu"}
actual={str(x.relative_to(root)) for x in seen}
assert not (actual & blocked),f"unexpected unwanted core dependencies: {actual&blocked}"
(ev/f"{args.mode}-path-closure.json").write_text(json.dumps({"members":sorted(actual),"edges":edges},indent=2))
# Reuse crate versions, package settings and lockfile, but exclude the other
# hundreds of workspace crates from resolution. Keep upstream source intact.
members=sorted(x for x in actual if x.startswith("rust/"))
probe=root/"rust/s01-probe";probe.mkdir(exist_ok=True);(probe/"src").mkdir(exist_ok=True)
shutil.copy(here/f"{args.mode}.rs",probe/"src/main.rs")
(probe/"Cargo.toml").write_text(f'''[package]
name = "s01-{args.mode}"
version = "0.1.0"
edition = "2024"
publish = false
license = "GPL-3.0-or-later"

[dependencies]
'''+''.join(f'southstar-{x} = {{ path = "../{x}" }}\n' for x in direct))
members.append("rust/s01-probe")
# No 64-bit native atomics on i486: replace explicit imports with a serialized
# compatibility counter; preserve any other imports in the same statement.
compat=root/"rust/s01-atomic";affected=[]
types={"AtomicU64","AtomicI64"}
rx=re.compile(r"\buse\s+(?:std|core)::sync::atomic::\{([^{};]+)\}\s*;",re.S)
for d in sorted(seen):
    changed=[]
    for f in (d/"src").rglob("*.rs"):
        s=f.read_text()
        if not any(t in s for t in types):continue
        def group(m):
            vals=[v.strip() for v in m.group(1).split(",") if v.strip()]
            move=[v for v in vals if v.split()[0] in types]
            if not move:return m.group(0)
            stay=[v for v in vals if v not in move]
            return ("use core::sync::atomic::{"+", ".join(stay)+"};\n" if stay else "")+"use s01_atomic::{"+", ".join(move)+"};"
        new=rx.sub(group,s)
        for ty in types:
            new=re.sub(r"\b(?:std|core)::sync::atomic::"+ty+r"\b","s01_atomic::"+ty,new)
        if new!=s:f.write_text(new);changed.append(str(f.relative_to(root)))
    if changed:
        mpath=d/"Cargo.toml";m=mpath.read_text()
        rel=os.path.relpath(compat,d)
        dep=f's01-atomic = {{ path = "{rel}" }}\n'
        if re.search(r'^\[dependencies\]\s*$',m,re.M):
            m=re.sub(r'^(\[dependencies\])\s*$',r'\1\n'+dep,m,count=1,flags=re.M)
        else:m+='\n[dependencies]\n'+dep
        mpath.write_text(m);affected.extend(changed)
if affected:
    compat.mkdir(exist_ok=True);(compat/"src").mkdir(exist_ok=True)
    shutil.copy(here/"atomic.rs",compat/"src/lib.rs")
    (compat/"Cargo.toml").write_text('[package]\nname="s01-atomic"\nversion="0.1.0"\nedition="2024"\npublish=false\nlicense="GPL-3.0-or-later"\n')
    members.append("rust/s01-atomic")
(ev/f"{args.mode}-atomic-patches.txt").write_text("\n".join(affected)+"\n")
# Redirect only this link name to a small explicitly implemented C ABI subset.
# If other GLib functionality is actually reachable, the native link must fail.
if "rust/glib" in actual:
    f=root/"rust/glib/src/lib.rs";s=f.read_text()
    needle='#[link(name = "glib-2.0")]'
    assert s.count(needle)==1
    f.write_text(s.replace(needle,'#[link(name = "s01_glib_compat", kind = "static")]'))
# The upstream repr(C) checks assume 8-byte double alignment. i486 SysV
# aligns doubles to 4 bytes. Preserve the original checks for other targets,
# and assert the corresponding native C layout on this target.
if args.mode=="cascade":
    abi_checks={
        "gradient.rs": ("Gradient", [("size_x",48,44),("has_from",88,84),("interp",132,124),("stops",168,156)]),
        "transform.rs": ("Op", [("m3d",56,52),("a_is_percent",184,180),("a_pct",200,196),("rem",240,236)]),
    }
    for name,(ty,fields) in abi_checks.items():
        f=root/"rust/css/src"/name
        s=f.read_text()
        rx=re.compile(r"const _: \(\) = assert!\(\n.*?\n\);",re.S)
        matches=[m for m in rx.finditer(s) if f"offset_of!({ty}," in m.group()]
        assert len(matches)==1, name
        m=matches[0]; old=m.group(); new=old
        for field,a,b in fields:
            needle=f"offset_of!({ty}, {field}) == {a}"
            assert needle in new
            new=new.replace(needle,f"offset_of!({ty}, {field}) == {b}")
        if ty=="Op":
            new=new.replace("size_of::<Op>() == 264","size_of::<Op>() == 260").replace("size_of::<Transform>() == 2120","size_of::<Transform>() == 2084")
        new=new.replace("assert!(\n","assert!(\n    core::mem::align_of::<f64>() == 4 &&\n",1)
        s=s[:m.start()]+'#[cfg(not(all(target_arch = "x86", target_pointer_width = "32")))]\n'+old+'\n#[cfg(all(target_arch = "x86", target_pointer_width = "32"))]\n'+new+s[m.end():]
        f.write_text(s)
        print("S01_ABI_PATCH",name,new)
# All package/feature settings and lints remain upstream.
f=root/"Cargo.toml";s=f.read_text()
s,n=re.subn(r'(?ms)^members\s*=\s*\[.*?^\]',"members = "+json.dumps(members,indent=4),s,count=1)
assert n==1
# No stripping before symbol audit; final binary is stripped by target objcopy.
s=s.replace("debug = false","debug = false\nstrip = false")
f.write_text(s)
# Explicitly record all nontrivial patches at the file level.
print("S01_PREPARED",args.mode,"members",len(members),"atomic_files",len(affected))
