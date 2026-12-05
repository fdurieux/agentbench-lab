import unittest, collections, tempfile
from pathlib import Path
import generate, oracle, independent, baseline, mutants
class WorkloadTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls): cls.rows,cls.manifest=generate.generate('agentbench-v1')
 def test_baseline(self):
  for c in baseline.cases():
   self.assertEqual(c['expected'],oracle.evaluate(c['input']),c['id']); self.assertEqual(c['expected'],independent.evaluate(c['input']),c['id'])
 def test_schema_oracles(self):
  for c in self.rows:
   self.assertEqual(set(c),{'id','split','group','critical','input','expected'}); self.assertEqual(c['expected'],independent.evaluate(c['input'])); self.assertEqual(c['expected'],oracle.evaluate(c['input']))
 def test_split(self):
  m=self.manifest['annotations']; anchors=collections.defaultdict(set)
  for c in self.rows: anchors[m[c['id']]['anchor']].add(c['split'])
  self.assertTrue(all(len(s)==1 for s in anchors.values())); self.assertEqual(len({generate.digest(c['input']) for c in self.rows}),len(self.rows)); self.assertEqual(len({c['id'] for c in self.rows}),len(self.rows))
  for split in ('visible','holdout'):
   subset=[c for c in self.rows if c['split']==split]; self.assertEqual(len(subset),len(self.rows)//2); self.assertEqual({m[c['id']]['difficulty'] for c in subset},{'easy','medium','hard'}); self.assertEqual(len({m[c['id']]['domain'] for c in subset}),6)
 def test_reproducibility(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=Path(d)/'a',Path(d)/'b'; generate.write('agentbench-v1',a); generate.write('agentbench-v1',b)
   for name in ('cases.json','manifest.json'): self.assertEqual((a/name).read_bytes(),(b/name).read_bytes())
  other,_=generate.generate('different'); self.assertEqual({c['id'] for c in other},{c['id'] for c in self.rows}); self.assertNotEqual(other,self.rows)
 def test_mutations(self):
  for name,fn in mutants.implementations():
   with self.subTest(mutant=name): self.assertTrue(any(fails(fn,c) for c in self.rows if c['split']=='holdout'))
def fails(fn,c):
 try: return fn(c['input'].copy())!=c['expected']
 except Exception: return True
if __name__=='__main__': unittest.main()
