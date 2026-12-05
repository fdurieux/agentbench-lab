import argparse, datetime as dt, hashlib, itertools, json
from pathlib import Path
import oracle, independent
VERSION='1'
def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True)
def digest(x): return hashlib.sha256(canonical(x).encode()).hexdigest()
def generate(seed):
    rows=[]; meta={}; seen=set()
    # Family grouping keeps all amount/status/date combinations for an anchor together.
    anchors=[('ordinary',dt.date(2026,6,1)),('month',dt.date(2026,1,17)),('year',dt.date(2026,12,18)),('leap',dt.date(2028,2,15)),('century',dt.date(2100,2,15)),('leap-century',dt.date(2000,2,15)),('ordinary',dt.date(2029,7,2)),('month',dt.date(2031,4,16)),('year',dt.date(2032,12,17)),('leap',dt.date(2036,2,15)),('century',dt.date(2200,2,15)),('leap-century',dt.date(2400,2,15))]
    # Exactly one anchor per calendar family visible; other is holdout.
    visible=set()
    for family in sorted({f for f,_ in anchors}):
        options=[a for f,a in anchors if f==family]
        visible.add(min(options,key=lambda a:digest([seed,family,a.isoformat()])))
    for family,a in anchors:
        for status,(amount_kind,p,b),(date_kind,req,target) in itertools.product(
            ['ACTIVE','CLOSED','SUSPENDED'], [('negative',-1,10000),('zero',0,10000),('one',1,10000),('partial',5000,10000),('below',9999,10000),('full',10000,10000),('above',10001,10000),('empty',1,0)],
            [(f'offset-{n}',a.isoformat(),(a+dt.timedelta(days=n)).isoformat()) for n in (-1,0,12,13,14,15,16,17,18,19,20,21,30)] + [('bad-request','bad', (a+dt.timedelta(days=14)).isoformat()),('bad-target',a.isoformat(),'2026-02-30'),('compact',a.isoformat(),'20260616'),('both-bad','bad','2026-02-30'),('nonleap',a.isoformat(),'2100-02-29'),('unpadded',a.isoformat(),'2026-6-16')]):
            x=dict(loan_status=status,requested_principal_cents=p,outstanding_principal_cents=b,request_date=req,requested_settlement_date=target)
            # Keep malformed requests anchor-specific, avoiding duplicates and cross-split leakage.
            if date_kind=='both-bad': x['request_date']='bad-'+a.isoformat()
            if date_kind=='bad-request': x['request_date']='bad-'+a.isoformat()
            h=digest(x)
            if h in seen: raise AssertionError('duplicate input')
            seen.add(h); expected=oracle.evaluate(x)
            if expected!=independent.evaluate(x): raise AssertionError(x)
            invalid_amount=not 0<p<=b
            date_invalid=not date_kind.startswith('offset-')
            short=date_kind.startswith('offset-') and int(date_kind[7:])<14
            faults=sum([status!='ACTIVE',invalid_amount,date_invalid or short])
            boundary=amount_kind in ('one','below','full','above','zero','empty') or date_kind in ('offset-13','offset-14','offset-15')
            weekend=not date_invalid and dt.date.fromisoformat(target).weekday()>=5
            difficulty='hard' if faults>=2 else 'medium' if boundary or weekend or date_invalid or family!='ordinary' else 'easy'
            group={'LOAN_NOT_ACTIVE':'loan status','INVALID_AMOUNT':'principal','INVALID_DATE':'calendar','NOTICE_TOO_SHORT':'notice',None:'calendar' if weekend or family!='ordinary' else 'valid'}[expected['reason']]
            cid='gen-'+h[:24]; split='visible' if a in visible else 'holdout'
            critical=expected['reason'] in ('INVALID_DATE','NOTICE_TOO_SHORT') or faults>=2
            rows.append(dict(id=cid,split=split,group=group,critical=critical,input=x,expected=expected))
            meta[cid]=dict(difficulty=difficulty,domain=family,anchor=a.isoformat(),amount_boundary=amount_kind,date_boundary=date_kind,weekend=weekend,fault_count=faults)
    rows.sort(key=lambda r:r['id'])
    return rows,dict(version=VERSION,seed=seed,case_sha256=digest(rows),annotations=meta)
def write(seed,out):
    rows,meta=generate(seed); out.mkdir(parents=True,exist_ok=True)
    for name,obj in [('cases.json',rows),('manifest.json',meta)]: (out/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')
    return rows,meta
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--seed',default='agentbench-v1'); p.add_argument('--out',type=Path,default=Path('generated')); a=p.parse_args(); write(a.seed,a.out)
