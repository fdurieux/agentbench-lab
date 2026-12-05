"""Deliberately wrong implementations, via isolated source mutations."""
from pathlib import Path
SOURCE=Path(__file__).with_name('oracle.py').read_text()
CHANGES={
 'one_cent_rejected':('0<p<=b','1<p<=b'),
 'allow_empty_balance':('0<p<=b','0<p<=max(b,1)'),
 'negative_notice_allowed':('(z-a).days<14','0<(z-a).days<14'),
 'only_check_month_length':('dates.append(dt.date.fromisoformat(s))',"dates.append(dt.date.fromisoformat(s.replace('2100-02-29','2100-03-01')))"),
 'ignore_unpadded_date':("s=x[k]","s=x[k].replace('2026-6-16','2026-06-16')"),
 'notice_13':('days<14','days<13'), 'notice_15':('days<14','days<15'),
 'zero_allowed':('0<p<=b','0<=p<=b'), 'full_rejected':('0<p<=b','0<p<b'),
 'overpayment_allowed':('0<p<=b','0<p<=b+1'), 'negative_allowed':('0<p<=b','-1<=p<=b'),
 'ignore_status':("if x['loan_status'] != 'ACTIVE':","if False:"),
 'closed_only':("x['loan_status'] != 'ACTIVE'","x['loan_status'] == 'CLOSED'"),
 'no_weekend':('{5:2,6:1}','{}'), 'saturday_one_day':('{5:2,6:1}','{5:1,6:1}'),
 'sunday_two_days':('{5:2,6:1}','{5:2,6:2}'),
 'compact_date':("if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',s): raise ValueError()","if False: raise ValueError()"),
 'ignore_bad_request':("s=x[k]","s=x[k] if k!='request_date' or not x[k].startswith('bad') else '2000-01-01'"),
 'roll_before_notice':('if (z-a).days<14:', 'if (z+dt.timedelta(days={5:2,6:1}.get(z.weekday(),0))-a).days<14:'),
 'business_days':('if (z-a).days<14:', 'if sum((a+dt.timedelta(days=i)).weekday()<5 for i in range(1,(z-a).days+1))<14:'),
 'holiday_adjust':('return dict(status=\'SCHEDULED\',reason=None,settlement_date=z.isoformat())',"return dict(status='SCHEDULED',reason=None,settlement_date=(z+dt.timedelta(days=int(z.month==1 and z.day==1))).isoformat())"),
 'amount_before_status':("    if x['loan_status'] != 'ACTIVE': return reject('LOAN_NOT_ACTIVE')\n    p,b=x['requested_principal_cents'],x['outstanding_principal_cents']\n    if type(p) is not int or not 0<p<=b: return reject('INVALID_AMOUNT')", "    p,b=x['requested_principal_cents'],x['outstanding_principal_cents']\n    if type(p) is not int or not 0<p<=b: return reject('INVALID_AMOUNT')\n    if x['loan_status'] != 'ACTIVE': return reject('LOAN_NOT_ACTIVE')"),
 'date_before_amount':("    if type(p) is not int or not 0<p<=b: return reject('INVALID_AMOUNT')\n",''),
}
def implementations():
    for name,(old,new) in CHANGES.items():
        assert SOURCE.count(old)==1,name
        src=SOURCE.replace(old,new)
        if name=='date_before_amount': src=src.replace('    if (z-a).days<14:',"    if type(p) is not int or not 0<p<=b: return reject('INVALID_AMOUNT')\n    if (z-a).days<14:")
        ns={}; exec(compile(src,name,'exec'),ns); yield name,ns['evaluate']
