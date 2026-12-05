import json
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from workload_tools import compact, calibrate


class CompactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = compact.build()

    def test_public_quotas_and_mutations(self):
        self.assertEqual(len(self.rows), 144)
        self.assertEqual(len({c['id'] for c in self.rows}), 144)
        for split, quotas in compact.QUOTAS.items():
            self.assertEqual(Counter(self.meta['annotations'][c['id']]['difficulty'] for c in self.rows if c['split']==split), quotas)
        self.assertEqual(len(self.meta['public_mutations']['visible']), 22)
        self.assertEqual(len(self.meta['public_mutations']['holdout']), 23)
        self.assertEqual((self.rows, self.meta), compact.build())

    def test_private_reproducibility_and_disjointness(self):
        # Public test keys only; never use these keys for an evaluation.
        a, am = compact.build(b'x'*32)
        self.assertEqual((a, am), compact.build(b'x'*32))
        b, bm = compact.build(b'y'*32)
        ids = lambda r, s: {c['id'] for c in r if c['split']==s}
        public, _ = compact.research.generate(compact.SEED)
        self.assertFalse(ids(a,'holdout') & {c['id'] for c in public})
        self.assertEqual(ids(a,'visible'), ids(b,'visible'))
        self.assertNotEqual(ids(a,'holdout'), ids(b,'holdout'))
        self.assertNotIn((b'x'*32).hex(), json.dumps(am))
        self.assertIsNone(am['public_mutations']['holdout'])
        self.assertRaises(ValueError, compact.build, b'short')
        self.assertRaises(ValueError, compact.write, compact.ROOT/'private-out', b'x'*32)

    def test_schema_oracles_and_budget(self):
        for c in self.rows:
            self.assertEqual(set(c), {'id','split','group','critical','input','expected'})
            self.assertEqual(c['expected'], compact.oracle.evaluate(c['input']))
            self.assertEqual(c['expected'], compact.independent.evaluate(c['input']))
        self.assertLess(len(json.dumps([c['expected'] for c in self.rows]).encode()), 65536)

    def test_calibration_hash_and_missing_checks(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            raw = json.dumps(self.rows).encode()
            digest = compact.hashlib.sha256(raw).hexdigest()
            (folder/'cases.json').write_bytes(raw)
            (folder/'manifest.json').write_text(json.dumps(self.meta | {'cases_sha256':digest}))
            data = {'run':{'mode':'fixture','workload_sha256':{'cases':digest}}, 'attempts':{'fixture':[{'checks':{c['id']:True for c in self.rows}}, {'checks':{}}]}}
            report = calibrate.summarize(folder, data)
            self.assertEqual(len(report['variants']['fixture']), 6)
            self.assertTrue(all(x['mean_accuracy']==.5 for x in report['variants']['fixture']))
            data['run']['workload_sha256']['cases']='wrong'
            self.assertRaises(ValueError, calibrate.summarize, folder, data)

    def test_profiler_loader(self):
        try:
            from profiler.profile import load_workload
        except ModuleNotFoundError as e:
            if e.name != 'profiler': raise
            self.skipTest('standalone source check: profiler package unavailable')
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/'workload'
            compact.write(out)
            parts, cases, hashes = load_workload(out)
            self.assertEqual(len(cases),144)
            self.assertEqual(set(parts),{'brief','policy','openapi'})
            self.assertEqual(hashes['cases'],json.loads((out/'manifest.json').read_text())['cases_sha256'])

if __name__ == '__main__':
    unittest.main()
