import collections,json
import generate,baseline,mutants,test_workload
r,m=generate.generate('agentbench-v1'); b=baseline.cases(); out={}
for name,fn in mutants.implementations():
 out[name]={k:sum(test_workload.fails(fn,c) for c in v) for k,v in [('baseline',b),('visible',[c for c in r if c['split']=='visible']),('holdout',[c for c in r if c['split']=='holdout'])]}
summary={'cases':len(r),'splits':dict(collections.Counter(c['split'] for c in r)),'difficulty':{s:dict(collections.Counter(m['annotations'][c['id']]['difficulty'] for c in r if c['split']==s)) for s in ['visible','holdout']},'mutants':out,'killed':{k:sum(v[k]>0 for v in out.values()) for k in ['baseline','visible','holdout']},'hash':m['case_sha256']}; print(json.dumps(summary,indent=2)); open('coverage.json','w').write(json.dumps(summary,indent=2)+'\n');open('baseline-cases.json','w').write(json.dumps(b,indent=2)+'\n')
