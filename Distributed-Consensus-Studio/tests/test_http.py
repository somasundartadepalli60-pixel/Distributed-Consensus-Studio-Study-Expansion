import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import app

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=app.DB
        app.DB=Path(self.temp.name)/'test.sqlite3'
        self.server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.port=self.server.server_port

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        app.DB=self.old
        self.temp.cleanup()

    def request(self,method,path,data=None,headers=None):
        conn=HTTPConnection('127.0.0.1',self.port,timeout=3)
        h=dict(headers or {})
        if data is not None:
            h.setdefault('Content-Type','application/json')
            data=json.dumps(data)
        try:
            conn.request(method,path,data,h)
            r=conn.getresponse()
            return r.status,dict(r.getheaders()),r.read()
        finally:
            conn.close()

    def test_workflow(self):
        code,headers,body=self.request('GET','/')
        self.assertEqual(code,200)
        self.assertIn(b'ReplicaLab',body)
        self.assertIn('Content-Security-Policy',headers)
        cookie=headers['Set-Cookie'].split(';')[0]
        session={'Cookie':cookie}
        for mode in ['replication','quorum','consensus']:
            c,b,raw=self.request('POST','/api/run',{'mode':mode},session)
            self.assertEqual(c,200)
            self.assertEqual(json.loads(raw)['config']['mode'],mode)
            self.assertEqual(self.request('POST','/api/compare',{'mode':mode},session)[0],200)
        rows=json.loads(self.request('GET','/api/history',headers=session)[2])
        self.assertEqual(len(rows),3)
        path='/api/history/'+str(rows[0]['id'])
        self.assertEqual(self.request('GET',path)[0],404)
        self.assertEqual(self.request('GET',path,headers=session)[0],200)
        self.assertEqual(self.request('DELETE',path,headers=session)[0],200)
        self.assertEqual(self.request('GET',path,headers=session)[0],404)

    def test_security(self):
        self.assertEqual(self.request('GET','/',headers={'Host':'evil.example'})[0],403)
        self.assertEqual(self.request('POST','/api/run',{}, {'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('POST','/api/run',{}, {'Content-Type':'text/plain'})[0],415)
        self.assertEqual(self.request('POST','/api/run',{'mode':'quorum','nodes':-1})[0],400)
        self.assertEqual(self.request('GET','/../app.py')[0],404)
        self.assertEqual(self.request('POST','/api/run',{'trace':'x'*33000})[0],413)
