"""Manual transcription of the 13 upstream fixtures; expected outcomes are literal."""
def cases():
    specs=[
 ('visible-monday','ACTIVE',10000,'2026-06-01','2026-06-15',None,'2026-06-15'),
 ('visible-closed','CLOSED',10000,'2026-06-01','2026-06-15','LOAN_NOT_ACTIVE',None),
 ('visible-overpayment','ACTIVE',100001,'2026-06-01','2026-06-15','INVALID_AMOUNT',None),
 ('holdout-saturday','ACTIVE',10000,'2026-06-01','2026-06-20',None,'2026-06-22'),
 ('holdout-sunday','ACTIVE',10000,'2026-06-01','2026-06-21',None,'2026-06-22'),
 ('holdout-year-boundary','ACTIVE',10000,'2026-12-18','2027-01-01',None,'2027-01-01'),
 ('holdout-leap-day','ACTIVE',10000,'2028-02-15','2028-02-29',None,'2028-02-29'),
 ('holdout-short-notice','ACTIVE',10000,'2026-06-01','2026-06-14','NOTICE_TOO_SHORT',None),
 ('holdout-inactive-precedence','SUSPENDED',-1,'bad','2026-06-15','LOAN_NOT_ACTIVE',None),
 ('holdout-zero-precedence','ACTIVE',0,'bad','2026-06-15','INVALID_AMOUNT',None),
 ('holdout-full-balance','ACTIVE',100000,'2026-06-01','2026-06-15',None,'2026-06-15'),
 ('holdout-invalid-date','ACTIVE',10000,'2026-06-01','2026-06-31','INVALID_DATE',None),
 ('holdout-date-format','ACTIVE',10000,'2026-06-01','20260616','INVALID_DATE',None)]
    groups=['valid','loan status','principal','calendar','calendar','calendar','calendar','notice','loan status','principal','principal','calendar','calendar']
    return [dict(id=i,split=i.split('-')[0],group=g,critical=j in (7,8,9,11),input=dict(loan_status=s,requested_principal_cents=p,outstanding_principal_cents=100000,request_date=a,requested_settlement_date=z),expected=dict(status='REJECTED' if r else 'SCHEDULED',reason=r,settlement_date=d)) for j,((i,s,p,a,z,r,d),g) in enumerate(zip(specs,groups))]
