import tempfile
import unittest
from pathlib import Path
import subprocess
from audit_code import analyze, main

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        def git(*args):
            return subprocess.check_output(['git','-C',str(self.repo),*args],stderr=subprocess.DEVNULL)
        git('init'); git('config','user.email','fixture@example.org'); git('config','user.name','Fixture')
        for f, source in {'case1/studies/a/model.py':'def f(x):\n    a=x+1\n    b=a*2\n    return b\n', 'case1/studies/b/model.py':'def g(x):\n    "doc"\n    a = x + 1\n    b = a * 2\n    return b\n', 'case1/studies/b/run.py':'import model\nimport pandapower as pp\npp.runpp(net)\n', 'case1/legacy/broken.py':'def broken(:\n'}.items():
            p=self.repo/f; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(source)
        git('add','.'); git('commit','-m','fixture')
        self.sha=git('rev-parse','HEAD').decode().strip()
    def test_pinned_inventory_and_parse_error(self):
        (self.repo/'case1/studies/b/run.py').write_text('raise RuntimeError("never execute")')
        sha, files, imports, funcs, calls, dups = analyze(self.repo,self.sha)
        self.assertEqual(sha,self.sha); self.assertEqual(len(files),4)
        self.assertEqual(sum(f['status']=='PARSE_ERROR' for f in files),1)
        self.assertTrue(any(c['call']=='pp.runpp' for c in calls))
    def test_exact_duplicate_and_ambiguous_import(self):
        _,_,imports,_,_,dups=analyze(self.repo,self.sha)
        self.assertEqual({d['function'] for d in dups},{'f','g'})
        self.assertTrue(any(i['module']=='model' and i['resolution']=='AMBIGUOUS' for i in imports))
    def test_all_scope(self):
        p=self.repo/'root_tool.py'; p.write_text('x=1\n')
        subprocess.check_call(['git','-C',str(self.repo),'add','root_tool.py'])
        subprocess.check_call(['git','-C',str(self.repo),'commit','-m','root tool'],stdout=subprocess.DEVNULL)
        self.assertEqual(len(analyze(self.repo,'HEAD')[1]),4)
        self.assertEqual(len(analyze(self.repo,'HEAD','all')[1]),5)
    def test_non_overwrite(self):
        out=self.repo/'audit'
        args=['--repo-root',str(self.repo),'--ref',self.sha,'--outdir',str(out)]
        main(args)
        self.assertTrue((out/'summary.json').exists())
        with self.assertRaises(FileExistsError):main(args)

if __name__=='__main__':unittest.main()
