"""Independent integer Gregorian arithmetic; no datetime or oracle import."""
import re

def leap(y): return y%4==0 and (y%100!=0 or y%400==0)
def months(y): return [31,28+leap(y),31,30,31,30,31,31,30,31,30,31]
def ordinal(y,m,d):
    q=y-1
    return 365*q+q//4-q//100+q//400+sum(months(y)[:m-1])+d

def parse(s):
    if not isinstance(s,str) or not re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}',s): return None
    y,m,d=map(int,s.split('-'))
    if not (1<=y<=9999 and 1<=m<=12 and 1<=d<=months(y)[m-1]): return None
    return ordinal(y,m,d)

def format_day(n):
    lo,hi=1,10000
    while hi-lo>1:
        mid=(lo+hi)//2
        if ordinal(mid,1,1)<=n: lo=mid
        else: hi=mid
    d=n-ordinal(lo,1,1)+1
    for m,length in enumerate(months(lo),1):
        if d<=length: return f'{lo:04d}-{m:02d}-{d:02d}'
        d-=length
    raise ValueError('outside supported calendar')

def evaluate(x):
    a,z=map(parse,(x['request_date'],x['requested_settlement_date']))
    p=x['requested_principal_cents']; b=x['outstanding_principal_cents']
    failures=[(x['loan_status']!='ACTIVE','LOAN_NOT_ACTIVE'),(not(type(p) is int and p in range(1,b+1)),'INVALID_AMOUNT'),(a is None or z is None,'INVALID_DATE'),(a is not None and z is not None and z-a<=13,'NOTICE_TOO_SHORT')]
    reasons=[r for condition,r in failures if condition]
    if reasons: return {'status':'REJECTED','reason':reasons[0],'settlement_date':None}
    while z%7 in (0,6): z+=1
    return {'status':'SCHEDULED','reason':None,'settlement_date':format_day(z)}
