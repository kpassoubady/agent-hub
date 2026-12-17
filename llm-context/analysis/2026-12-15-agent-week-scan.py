import json,glob,os,sys,time,collections
from datetime import datetime
P=lambda s:datetime.fromisoformat(s.replace('Z','+00:00'))
days=float(sys.argv[1]) if len(sys.argv)>1 else 7
cut=time.time()-days*86400
out=[]
def scan(path,kind):
    tools=collections.Counter();ids=set();msgs={};reqs=[];asst_ts=[];ts=[]
    for l in open(path,errors='ignore'):
        try:r=json.loads(l)
        except:continue
        t=r.get('timestamp')
        if not t:continue
        try:T=P(t)
        except:continue
        ts.append(T)
        ty=r.get('type')
        if ty=='api-request':reqs.append(T)
        if ty=='assistant':
            asst_ts.append(T);m=r.get('message') or {}
            if m.get('id'):msgs[m['id']]=(m.get('model'),(m.get('usage') or {}).get('output_tokens',0),r.get('effort'))
            for c in m.get('content') or []:
                if isinstance(c,dict) and c.get('type')=='tool_use' and c['id'] not in ids:
                    ids.add(c['id']);tools[c.get('name','?')]+=1
    if not ts:return
    ts.sort();reqs.sort();asst_ts.sort()
    # unanswered: request with no assistant row between it and the next request (or end)
    un=0;unsec=0;maxun=0
    for i,q in enumerate(reqs):
        nxt=reqs[i+1] if i+1<len(reqs) else None
        has=any(a>=q and (nxt is None or a<nxt) for a in asst_ts)
        if not has and nxt is not None:
            d=(nxt-q).total_seconds();un+=1;unsec+=d;maxun=max(maxun,d)
    meta={}
    mp=path[:-6]+'.meta.json'
    if os.path.exists(mp):
        try:meta=json.load(open(mp))
        except:pass
    models=collections.Counter(v[0] for v in msgs.values())
    eff=collections.Counter(v[2] for v in msgs.values())
    out.append(dict(kind=kind,path=path,proj=path.split('/projects/')[1].split('/')[0].replace('-Users-kangs-code-github-',''),
      agent=meta.get('agentType','(main)'),desc=(meta.get('description') or '')[:50],pinned=meta.get('model'),
      model=','.join(f'{m}' for m,_ in models.most_common(2)),effort=','.join(str(e) for e,_ in eff.most_common(1)),
      start=ts[0].isoformat()[:16],mins=round((ts[-1]-ts[0]).total_seconds()/60,1),
      calls=sum(tools.values()),reads=sum(tools[t] for t in('Read','Grep','Glob')),bash=tools['Bash'],writes=sum(tools[t] for t in('Write','Edit','MultiEdit')),
      top=dict(tools.most_common(3)),reqs=len(reqs),unans=un,unans_min=round(unsec/60,1),max_unans_min=round(maxun/60,1),
      outtok=sum(v[1] for v in msgs.values()),finished=meta.get('finished'),stopped=meta.get('stoppedByUser')))
for f in glob.glob(os.path.expanduser('~/.claude/projects/*/*/subagents/agent-*.jsonl')):
    if os.path.getmtime(f)>=cut:scan(f,'sub')
for f in glob.glob(os.path.expanduser('~/.claude/projects/*/*.jsonl')):
    if os.path.getmtime(f)>=cut:scan(f,'main')
json.dump(out,open('/tmp/wk/out.json','w'))
print(len(out),'transcripts',sum(o['kind']=='sub' for o in out),'subagents')
