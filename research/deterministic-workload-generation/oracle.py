"""Ordered policy implementation, standard library only."""
import datetime as dt
import re

def evaluate(x):
    def reject(reason): return dict(status='REJECTED',reason=reason,settlement_date=None)
    if x['loan_status'] != 'ACTIVE': return reject('LOAN_NOT_ACTIVE')
    p,b=x['requested_principal_cents'],x['outstanding_principal_cents']
    if type(p) is not int or not 0<p<=b: return reject('INVALID_AMOUNT')
    try:
        dates=[]
        for k in ('request_date','requested_settlement_date'):
            s=x[k]
            if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',s): raise ValueError()
            dates.append(dt.date.fromisoformat(s))
        a,z=dates
    except (ValueError,TypeError): return reject('INVALID_DATE')
    if (z-a).days<14: return reject('NOTICE_TOO_SHORT')
    z+=dt.timedelta(days={5:2,6:1}.get(z.weekday(),0))
    return dict(status='SCHEDULED',reason=None,settlement_date=z.isoformat())
