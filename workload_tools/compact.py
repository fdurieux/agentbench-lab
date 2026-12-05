"""Build a compact opt-in workload from the frozen research baseline."""
import argparse
from collections import Counter
from datetime import date, timedelta
import hashlib
import hmac
import itertools
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'research' / 'deterministic-workload-generation'
sys.path.insert(0, str(BASE))
import generate as research
import oracle
import independent
import mutants
sys.path.pop(0)

QUOTAS = {'visible': {'easy': 12, 'medium': 18, 'hard': 18},
          'holdout': {'easy': 12, 'medium': 42, 'hard': 42}}
SEED = 'agentbench-v1'


def rank(seed, value):
    return research.digest([seed, value])


def features(case, m):
    x = case['input']
    return {('domain', m['domain']), ('amount', m['amount_boundary']),
            ('date', m['date_boundary']), ('status', x['loan_status']),
            ('reason', case['expected']['reason']), ('weekend', m['weekend']),
            ('faults', m['fault_count']),
            ('amount-date', m['amount_boundary'], m['date_boundary']),
            ('status-reason', x['loan_status'], case['expected']['reason']),
            ('domain-difficulty', m['domain'], m['difficulty'])}


def select(rows, annotations, split, seed, mutation_gate=False):
    """Fixed quotas; prioritize public mutation witnesses, then unseen features."""
    rows = [c for c in rows if c['split'] == split]
    quota = QUOTAS[split].copy()
    fs = {c['id']: features(c, annotations[c['id']]) for c in rows}
    order = {c['id']: rank(seed, c['id']) for c in rows}
    kills = {c['id']: set() for c in rows}
    if mutation_gate:
        for name, fn in mutants.implementations():
            for c in rows:
                try:
                    wrong = fn(c['input'].copy()) != c['expected']
                except Exception:
                    wrong = True
                if wrong:
                    kills[c['id']].add(name)
    required = set().union(*kills.values())
    selected, covered, caught = [], set(), set()
    scheduled_goal = {'visible': 12, 'holdout': 24}[split]
    scheduled = 0
    while sum(quota.values()):
        options = [c for c in rows if quota[annotations[c['id']]['difficulty']] > 0]
        if not options:
            raise ValueError(f'insufficient cases for {split} quotas: {quota}')
        best = min(options, key=lambda c: (-len(kills[c['id']] - caught),
                    -int(scheduled < scheduled_goal and c['expected']['status'] == 'SCHEDULED'),
                    -sum(3 if len(f) == 2 else 1 for f in fs[c['id']] - covered),
                    order[c['id']]))
        cid = best['id']
        selected.append(best)
        scheduled += int(best['expected']['status'] == 'SCHEDULED')
        covered.update(fs[cid]); caught.update(kills[cid])
        quota[annotations[cid]['difficulty']] -= 1
        rows.remove(best)
    if scheduled < scheduled_goal:
        raise ValueError(f'compact {split} lacks scheduled outcomes')
    if required != caught:
        raise ValueError(f'compact {split} lost public mutation coverage: {sorted(required-caught)}')
    return selected, sorted(caught)


def private_pool(key, public_anchors):
    """Secret-keyed calendar anchors, never persisted in source control."""
    if len(key) < 32:
        raise ValueError('private key must contain at least 32 random bytes')
    def pick(family, options):
        options = [a for a in options if a.isoformat() not in public_anchors]
        return min(options, key=lambda a: hmac.digest(key, (family + ':' + a.isoformat()).encode(), 'sha256'))
    years = range(1700, 3000)
    pools = {
        'ordinary': [date(y, 6, d) for y in years for d in range(1, 21) if date(y, 6, d).weekday() == 0],
        'month': [date(y, 4, d) for y in years for d in (16, 17)],
        'year': [date(y, 12, 18) for y in years if date(y+1, 1, 1).weekday() < 5],
        'leap': [date(y, 2, 15) for y in years if y % 4 == 0 and y % 100 != 0],
        'century': [date(y, 2, 15) for y in years if y % 100 == 0 and y % 400 != 0],
        'leap-century': [date(y, 2, 15) for y in years if y % 400 == 0],
    }
    rows, meta = [], {}
    for family, options in pools.items():
        a = pick(family, options)
        amounts = [('negative', -1, 10000), ('zero', 0, 10000), ('one', 1, 10000),
                   ('partial', 5000, 10000), ('below', 9999, 10000), ('full', 10000, 10000),
                   ('above', 10001, 10000), ('empty', 1, 0)]
        dates = [(f'offset-{n}', a.isoformat(), (a+timedelta(days=n)).isoformat())
                 for n in (-1, 0, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 30)]
        bad = f'bad-{a.isoformat()}'
        invalid = f'{a.year:04d}-02-30'
        target = (a+timedelta(days=14)).isoformat()
        dates += [('bad-request', bad, target), ('bad-target', a.isoformat(), invalid),
                  ('compact', a.isoformat(), target.replace('-', '')), ('both-bad', bad, invalid),
                  ('nonleap', a.isoformat(), f'{a.year if family == "century" or a.year%4 else a.year+1:04d}-02-29'),
                  ('unpadded', a.isoformat(), f'{a.year:04d}-6-16')]
        for status, (amount, p, b), (kind, req, target) in itertools.product(
                ['ACTIVE', 'CLOSED', 'SUSPENDED'], amounts, dates):
            x = dict(loan_status=status, requested_principal_cents=p, outstanding_principal_cents=b,
                     request_date=req, requested_settlement_date=target)
            result = oracle.evaluate(x)
            if result != independent.evaluate(x):
                raise ValueError('private oracle disagreement')
            cid = 'gen-' + research.digest(x)[:24]
            invalid_date = not kind.startswith('offset-')
            short = not invalid_date and int(kind[7:]) < 14
            faults = sum((status != 'ACTIVE', not 0 < p <= b, invalid_date or short))
            weekend = not invalid_date and date.fromisoformat(target).weekday() >= 5
            boundary = amount in ('one', 'below', 'full', 'above', 'zero', 'empty') or kind in ('offset-13', 'offset-14', 'offset-15')
            difficulty = 'hard' if faults >= 2 else 'medium' if boundary or weekend or invalid_date or family != 'ordinary' else 'easy'
            group = {'LOAN_NOT_ACTIVE':'loan status', 'INVALID_AMOUNT':'principal', 'INVALID_DATE':'calendar',
                     'NOTICE_TOO_SHORT':'notice', None:'calendar' if weekend or family != 'ordinary' else 'valid'}[result['reason']]
            rows.append(dict(id=cid, split='holdout', group=group, critical=result['reason'] in ('INVALID_DATE','NOTICE_TOO_SHORT') or faults>=2, input=x, expected=result))
            meta[cid] = dict(difficulty=difficulty, domain=family, anchor=a.isoformat(), amount_boundary=amount,
                             date_boundary=kind, weekend=weekend, fault_count=faults)
    return rows, meta


def build(key=None):
    public, manifest = research.generate(SEED)
    annotations = manifest['annotations']
    visible, vk = select(public, annotations, 'visible', SEED, True)
    if key is None:
        holdout, hk = select(public, annotations, 'holdout', SEED, True)
    else:
        anchors = {m['anchor'] for m in annotations.values()}
        # Also exclude anchors in the original regression set.
        anchors.update(c['input']['request_date'] for c in json.loads((BASE/'baseline-cases.json').read_text()))
        pool, pm = private_pool(key, anchors)
        if {c['id'] for c in pool} & {c['id'] for c in public}:
            raise ValueError('private/public input collision')
        annotations = annotations | pm
        holdout, hk = select(pool, pm, 'holdout', hmac.digest(key, b'selection-v1', 'sha256').hex())
    rows = sorted(visible + holdout, key=lambda c: c['id'])
    if len({c['id'] for c in rows}) != len(rows):
        raise ValueError('duplicate compact inputs')
    return rows, dict(version='compact-v1', mode='private' if key is not None else 'public-demo',
                      source=SEED, quotas=QUOTAS, public_mutations={'visible': vk, 'holdout': hk if key is None else None},
                      annotations={c['id']: annotations[c['id']] for c in rows})


def write(out, key=None):
    out = Path(out).resolve()
    if key is not None and out.is_relative_to(ROOT):
        raise ValueError('private output must be outside the repository')
    rows, manifest = build(key)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in ('README.md', 'policy.md', 'openapi.yaml'):
        shutil.copyfile(ROOT/'workload'/name, out/name)
    data = (json.dumps(rows, indent=2, sort_keys=True)+'\n').encode()
    manifest['cases_sha256'] = hashlib.sha256(data).hexdigest()
    (out/'cases.json').write_bytes(data)
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n')
    return rows, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--private-key', type=Path, help='external file containing at least 32 random bytes')
    args = parser.parse_args()
    if args.private_key and args.private_key.resolve().is_relative_to(ROOT):
        parser.error('private key must be stored outside the repository')
    rows, manifest = write(args.out, args.private_key.read_bytes() if args.private_key else None)
    print(f"{manifest['mode']}: {len(rows)} cases; {dict(Counter(c['split'] for c in rows))}")


if __name__ == '__main__':
    main()
