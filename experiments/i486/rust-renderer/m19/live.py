"""The real browser, not curl, is the primary live-site diagnostic."""
import subprocess,sys,os,json,re
from pathlib import Path
binary,output=map(lambda x:Path(x).resolve(),sys.argv[1:])
output.mkdir(parents=True,exist_ok=True)
for label,budget in [('github-default',512),('github-budget-2m',2048)]:
 env=os.environ.copy()
 env['M19_CSS_BUDGET_KIB']=str(budget)
 cmd=['qemu-i386','-cpu','486',str(binary),'--trusted-network','--capture','https://github.com/',str(output/(label+'.png'))]
 try:
  p=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
  log=p.stdout.decode(errors='replace');rc=p.returncode
 except subprocess.TimeoutExpired as e:
  log=(e.stdout or b'').decode(errors='replace');rc=124
 (output/(label+'.log')).write_text(log)
 lines=[s for s in log.splitlines() if 'M19 CSS' in s or 'M13 CSS ' in s or 'M14 CSS sheets=' in s or 'M13 DOCUMENT ' in s or s.startswith('M13:')]
 item=dict(case=label,rc=rc,diagnostics=lines,css_accepted=len(re.findall(r'M19 CSS ACCEPT ',log)),budget_rejections=len(re.findall(r'M19 CSS REJECT budget',log)),capture=(output/(label+'.png')).exists())
 print('M19_LIVE',json.dumps(item),flush=True)
 # A larger budget is informative only when the default budget was exhausted.
 if label=='github-default' and not item['budget_rejections']:break
