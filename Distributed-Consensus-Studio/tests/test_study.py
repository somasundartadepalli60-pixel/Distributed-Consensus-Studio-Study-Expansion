"""Regression coverage of the workbench and simulator-specific study presets."""
import copy
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from http.cookiejar import CookieJar
from urllib.request import build_opener, HTTPCookieProcessor, Request
from urllib.error import HTTPError
from pathlib import Path

from study_modes import MODES
from study.design import validate_design, configurations, digest, locate, replace
from study.analysis import execute, replay, compare_reports, regression
from study.store import Repository, Conflict
from study.http import attach

class StudyTests(unittest.TestCase):
    def setUp(self):
        self.key=next(iter(MODES))
        self.mode=MODES[self.key]
        self.plan=self.mode.example(self.key)

    def test_all_example_modes(self):
        for key,mode in MODES.items():
            with self.subTest(mode=key):
                report=execute(mode.example(key),MODES)
                self.assertGreater(len(report['runs']),0)
                self.assertEqual(report['failed_runs'],0)
                self.assertTrue(report['variants'])
                self.assertTrue(replay(report,1,MODES)['matches'])

    def test_study_determinism(self):
        a=execute(self.plan,MODES)
        b=execute(self.plan,MODES)
        self.assertEqual(digest(a),digest(b))

    def test_one_factor_design(self):
        plan=copy.deepcopy(self.plan)
        plan['method']='one-at-a-time'
        normalized=validate_design(plan,MODES)
        runs=list(configurations(normalized,self.mode))
        self.assertLessEqual(len(runs),(1+sum(len(f['values']) for f in plan['factors']))*len(plan['seeds']))
        self.assertEqual(runs[0]['changes'],{})

    def test_invalid_factor(self):
        plan=copy.deepcopy(self.plan)
        plan['factors']=[{'path':'/nonexistent','values':[1]}]
        with self.assertRaises(ValueError):
            validate_design(plan,MODES)

    def test_duplicate_objective(self):
        self.plan['objectives']=[self.plan['objectives'][0]]*2
        with self.assertRaises(ValueError):
            validate_design(self.plan,MODES)

    def test_invalid_seeds(self):
        self.plan['seeds']=[17,17]
        with self.assertRaises(ValueError):
            validate_design(self.plan,MODES)

    def test_pointer_escape(self):
        original={'a/b':{'~field':[1,2]}}
        modified=copy.deepcopy(original)
        replace(modified,'/a~1b/~0field/1',9)
        self.assertEqual(locate(modified,'/a~1b/~0field/1'),9)
        self.assertEqual(locate(original,'/a~1b/~0field/1'),2)

    def test_comparison_and_regression(self):
        report=execute(self.plan,MODES)
        comparison=compare_reports(report,report)
        self.assertTrue(comparison['metrics'])
        self.assertTrue(all(row['difference']==0 for row in comparison['metrics']))
        checks=regression(report,self.plan['objectives'],MODES)
        self.assertEqual(len(checks['runs']),len(report['runs']))

    def test_saved_records_and_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            repo=Repository(Path(directory)/'test.sqlite')
            saved=repo.save('alice',self.plan)
            self.assertEqual(saved['version'],1)
            newer=repo.revise('alice',saved['id'],1,self.plan)
            self.assertEqual(newer['version'],2)
            with self.assertRaises(Conflict):
                repo.revise('alice',saved['id'],1,self.plan)
            with self.assertRaises(LookupError):
                repo.plan('bob',saved['id'])
            result=execute(self.plan,MODES)
            report=repo.save_report('alice',result,saved['id'],2)
            self.assertEqual(repo.note('alice',report['id'],'Recorded observation')['notes'][0]['body'],'Recorded observation')
            with self.assertRaises(LookupError):
                repo.note('bob',report['id'],'Not allowed')
            repo.delete('alice','study_plans',saved['id'])
            self.assertIsNone(repo.report('alice',report['id'])['plan_id'])
            repo.delete('alice','study_reports',report['id'])
            self.assertEqual(repo.reports('alice'),[])

    def test_live_http_workflow(self):
        import app
        with tempfile.TemporaryDirectory() as directory:
            handler=attach(app.Handler,MODES,Path(app.__file__).parent,Path(directory)/'studies.sqlite')
            server=ThreadingHTTPServer(('127.0.0.1',0),handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            first=build_opener(HTTPCookieProcessor(CookieJar()))
            second=build_opener(HTTPCookieProcessor(CookieJar()))
            base=f'http://127.0.0.1:{server.server_port}'
            def request(path,method='GET',body=None,client=first,headers=None):
                payload=json.dumps(body).encode() if body is not None else None
                req=Request(base+path,data=payload,method=method,headers={'Content-Type':'application/json'}|(headers or {}))
                try:
                    with client.open(req,timeout=20) as response:
                        return response.status,response.read()
                except HTTPError as exc:
                    return exc.code,exc.read()
            try:
                self.assertEqual(request('/study')[0],200)
                self.assertEqual(request('/study.js')[0],200)
                self.assertEqual(request('/study.css')[0],200)
                self.assertEqual(request('/api/study/modes')[0],200)
                code,data=request('/api/study/plans','POST',self.plan)
                self.assertEqual(code,201,data)
                saved=json.loads(data)
                ident=saved['id']
                self.assertEqual(request(f'/api/study/plans/{ident}',client=second)[0],404)
                self.assertEqual(request('/api/study/plans','POST',self.plan,headers={'Origin':'https://untrusted.invalid'})[0],403)
                code,data=request(f'/api/study/plans/{ident}/execute','POST',{})
                self.assertEqual(code,201,data)
                report=json.loads(data)
                rid=report['id']
                self.assertEqual(request(f'/api/study/reports/{rid}',client=second)[0],404)
                code,data=request(f'/api/study/reports/{rid}/replay','POST',{'index':1})
                self.assertEqual(code,200,data)
                self.assertTrue(json.loads(data)['matches'])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

if __name__=='__main__':
    unittest.main()
