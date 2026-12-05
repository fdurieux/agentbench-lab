"""Summarize observed attempt-level accuracy by split and structural difficulty."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path


def summarize(workload, results):
    workload = Path(workload)
    raw = (workload/'cases.json').read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    manifest = json.loads((workload/'manifest.json').read_text())
    if digest != manifest['cases_sha256'] or digest != results['run']['workload_sha256']['cases']:
        raise ValueError('workload hash mismatch')
    rows = json.loads(raw)
    ids = {c['id'] for c in rows}
    if ids != set(manifest['annotations']):
        raise ValueError('manifest case ids mismatch')
    output = {'mode': results['run']['mode'], 'suite_mode': manifest['mode'],
              'cases_sha256': digest, 'variants': {}}
    for variant, attempts in results['attempts'].items():
        if not attempts:
            raise ValueError('empty attempts')
        buckets = defaultdict(list)
        for c in rows:
            buckets[(c['split'], manifest['annotations'][c['id']]['difficulty'])].append(c['id'])
        stats = []
        for (split, difficulty), subset in sorted(buckets.items()):
            fractions = []
            for attempt in attempts:
                checks = attempt['checks']
                if set(checks) - ids or any(type(v) is not bool for v in checks.values()):
                    raise ValueError('invalid check results')
                fractions.append(sum(checks.get(cid, False) for cid in subset)/len(subset))
            stats.append(dict(split=split, difficulty=difficulty, cases=len(subset), attempts=len(fractions),
                              mean_accuracy=sum(fractions)/len(fractions), min_attempt_accuracy=min(fractions),
                              max_attempt_accuracy=max(fractions)))
        output['variants'][variant] = stats
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workload', required=True, type=Path)
    p.add_argument('--results', required=True, type=Path)
    args = p.parse_args()
    print(json.dumps(summarize(args.workload, json.loads(args.results.read_text())), indent=2))

if __name__ == '__main__':
    main()
