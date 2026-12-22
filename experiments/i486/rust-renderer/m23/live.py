"""Real public URLs through the new i486 browser; record screenshots and reasons."""
import subprocess,sys,os,json,re,time
from pathlib import Path
binary,output=map(lambda x:Path(x).resolve(),sys.argv[1:])
output.mkdir(parents=True,exist_ok=True)
cases=[
 ('github-home','https://github.com/',{}),
 ('github-home-ratio-off','https://github.com/',{'M23_NO_RATIO_CALC':'1'}),
 ('github-repository','https://github.com/tuckermclean/weststar-sdl-browser',{}),
 ('google-news','https://news.google.com/',{}),
]
for label,url,extra in cases:
 env=os.environ.copy()
 for k in ('M19_CSS_BUDGET_KIB','M20_DOC_BUDGET_KIB','M20_NO_PRUNE'):env.pop(k,None)
 env.update(extra);env["M21_LAYOUT_DIAG"]="1";env["M23_LAYOUT_TRACE"]=str(output/(label+".tsv"))
 rss=output/(label+'.rss')
 cmd=['/usr/bin/time','-f','host_qemu_maxrss_kib=%M','-o',str(rss),'qemu-i386','-cpu','486',str(binary),'--trusted-network','--capture',url,str(output/(label+'.png'))]
 t=time.monotonic()
 try:
  p=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=110)
  log=p.stdout.decode(errors='replace');rc=p.returncode
 except subprocess.TimeoutExpired as e:
  log=(e.stdout or b'').decode(errors='replace');rc=124
 (output/(label+'.log')).write_text(log)
 lines=[s for s in log.splitlines() if 'M19 CSS' in s or 'M20 CSS' in s or 'M21 SVG' in s or 'M21 LAYOUT' in s or 'M22 CQ' in s or 'M23 TRACE' in s or 'M13 CSS ' in s or 'M14 CSS sheets=' in s or 'M13 DOCUMENT ' in s or s.startswith('M13:')]
 item=dict(case=label,rc=rc,seconds=round(time.monotonic()-t,2),host_qemu_maxrss=rss.read_text().strip() if rss.exists() else None,diagnostics=lines,css_accepted=len(re.findall(r'M19 CSS ACCEPT ',log)),budget_rejections=len(re.findall(r'M19 CSS REJECT budget',log)),capture=(output/(label+'.png')).exists())
 print('M23_LIVE',json.dumps(item),flush=True)
