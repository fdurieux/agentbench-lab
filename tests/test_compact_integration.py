"""Real sandbox integration gate: requires a sandbox-capable Linux host."""
import json
from pathlib import Path
import tempfile
import unittest

from profiler.profile import load_config, load_workload, run
from sandbox_support import needs_sandbox
from workload_tools import compact, calibrate


class CompactIntegration(unittest.TestCase):
    @needs_sandbox
    def test_fixture_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            out = folder/'workload'
            compact.write(out)
            config = {'mode':'fixture', 'baseline':'reference', 'repetitions':1,
                      'slo_s':60, 'min_pass_rate':1, 'min_on_time_rate':1,
                      'max_critical_failures':0, 'judge_timeout_s':10,
                      'variants':[
                        {'id':'reference','model':'fixture-reference','workflow':'inline','pricing':{}},
                        {'id':'weak','model':'fixture-short-notice','workflow':'inline','pricing':{}}]}
            path = folder/'config.json'
            path.write_text(json.dumps(config))
            results, traces = run(load_config(path), load_workload(out))
            rows = {r['id']:r for r in results['variants']}
            self.assertEqual(rows['reference']['accepted'],1)
            self.assertEqual(rows['weak']['accepted'],0)
            self.assertEqual(results['ranking'],['reference'])
            self.assertEqual(len(traces),2)
            report = calibrate.summarize(out,results)
            self.assertTrue(all(s['mean_accuracy']==1 for s in report['variants']['reference']))
            self.assertTrue(any(s['split']=='holdout' and s['mean_accuracy']<1 for s in report['variants']['weak']))

if __name__ == '__main__':
    unittest.main()
