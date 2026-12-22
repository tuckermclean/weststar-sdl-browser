"""Rank real geometry discrepancies without conflating normal font differences."""
import csv,sys,json,math
from pathlib import Path
from collections import defaultdict
out=Path(sys.argv[1])
def read(p):
 with p.open() as f:
  rows=list(csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE))
 ret={}
 for r in rows:
  try:
   for k in ('x','y','w','h'):r[k]=float(r[k])
  except (KeyError,TypeError,ValueError):continue
  if not all(math.isfinite(r[k]) for k in ('x','y','w','h')):continue
  if r['path'] not in ret or ret[r['path']]['h']<r['h']:ret[r['path']]=r
 return ret
def fp(r):return (r['tag'].lower(),r['id'],' '.join(r['class'].split()))
for case in ('github-home','github-repository','google-news','github-home-ratio-off'):
 a=out/(case+'.tsv');b=out/(case.replace('-ratio-off','')+'-chromium.tsv')
 if not(a.exists() and b.exists()):print('M23_COMPARE missing traces',case);continue
 west,chrome=read(a),read(b)
 unmatched=defaultdict(list)
 for r in chrome.values():unmatched[fp(r)].append(r)
 leftfp=defaultdict(int)
 for r in west.values():leftfp[fp(r)]+=1
 matches=[]
 for path,w in west.items():
  c=chrome.get(path)
  mode='path'
  if c is None or fp(c)!=fp(w):
   cand=unmatched[fp(w)]
   if len(cand)!=1 or leftfp[fp(w)]!=1 or not (w['id'] or w['class']):continue
   c=cand[0];mode='unique-class-or-id'
  matches.append(dict(path=path,match=mode,tag=w['tag'],id=w['id'],cl=w['class'],excess=round(w['h']-c['h'],2),west=w,chromium=c))
 ranked=sorted(matches,key=lambda x:x['excess'],reverse=True)
 # Largest parents reveal which section inflates. Smallest offending
 # descendants pinpoint the origin, rather than repeating ancestor totals.
 positive={r['path']:r for r in matches if r['excess']>100}
 leaves=[r for path,r in positive.items() if not any(q.startswith(path+'/') and v['excess']>=r['excess']*.5 for q,v in positive.items())]
 leaves.sort(key=lambda x:x['excess'],reverse=True)
 report=dict(case=case,west_boxes=len(west),chrome_boxes=len(chrome),matches=len(matches),largest=ranked[:35],local=leaves[:35])
 (out/(case+'-geometry-diff.json')).write_text(json.dumps(report,indent=2))
 print('M23_COMPARE',json.dumps(dict(case=case,matched=len(matches),west=len(west),chrome=len(chrome),largest=[(x['tag'],x['id'],x['cl'][:80],x['west']['h'],x['chromium']['h']) for x in ranked[:12]],local=[(x['tag'],x['id'],x['cl'][:80],x['west']['h'],x['chromium']['h']) for x in leaves[:12]])),flush=True)
