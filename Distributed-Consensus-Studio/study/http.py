"""Add study routes without replacing the existing HTTP interfaces."""
from http.cookies import SimpleCookie,CookieError
from urllib.parse import urlsplit
from pathlib import Path
import json
import re
import secrets
from threading import BoundedSemaphore
from .analysis import execute,compare_reports,replay,regression
from .design import validate_design, configurations, canonical
from .store import Repository, Conflict

ASSETS={'/study':('study.html','text/html; charset=utf-8'),
        '/study.js':('study.js','application/javascript'),
        '/study.css':('study.css','text/css')}
SEMAPHORE=BoundedSemaphore(2)

def attach(base,modes,root,db_path):
    repo=Repository(db_path)
    static=Path(root)/'static'
    class StudyHandler(base):
        def study_owner(self):
            cookies=SimpleCookie()
            try:
                cookies.load(self.headers.get('Cookie',''))
                token=cookies['study_session'].value
                if re.fullmatch('[a-f0-9]{64}',token):
                    return token
            except (CookieError,KeyError,ValueError):
                pass
            self.study_token=secrets.token_hex(32)
            return self.study_token

        def study_send(self,status,payload,mime='application/json'):
            data=canonical(payload).encode() if mime=='application/json' else payload
            self.send_response(status)
            for key,value in {
                'Content-Type':mime,'Content-Length':str(len(data)),
                'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                'X-Frame-Options':'DENY','Referrer-Policy':'no-referrer',
                'Content-Security-Policy':"default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            }.items():
                self.send_header(key,value)
            if getattr(self,'study_token',None):
                self.send_header('Set-Cookie',f'study_session={self.study_token}; HttpOnly; SameSite=Strict; Path=/')
            self.end_headers()
            self.wfile.write(data)

        def study_allowed(self,write):
            host=self.headers.get('Host','')
            port=self.server.server_port
            if host not in (f'127.0.0.1:{port}',f'localhost:{port}'):
                return False
            if write:
                return self.headers.get('Origin') in (None,'http://'+host) and self.headers.get('Sec-Fetch-Site')!='cross-site'
            return True

        def study_body(self):
            if self.headers.get_content_type()!='application/json':
                raise ValueError('JSON content type required')
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=262144:
                raise ValueError('Invalid request size')
            return json.loads(self.rfile.read(size))

        def study_dispatch(self,method):
            path=urlsplit(self.path).path
            if path not in ASSETS and not path.startswith('/api/study'):
                return False
            if not self.study_allowed(method!='GET'):
                self.study_send(403,{'error':'Host or origin rejected'})
                return True
            owner=self.study_owner()
            try:
                if method=='GET' and path in ASSETS:
                    file,mime=ASSETS[path]
                    self.study_send(200,(static/file).read_bytes(),mime)
                else:
                    body=self.study_body() if method in ('POST','PUT') else None
                    status,result=self.route_study(method,path,owner,body)
                    self.study_send(status,result)
            except Conflict as exc:
                self.study_send(409,{'error':str(exc)})
            except LookupError as exc:
                self.study_send(404,{'error':str(exc)})
            except (ValueError,TypeError,KeyError,IndexError,OverflowError,AttributeError,RecursionError) as exc:
                self.study_send(400,{'error':str(exc)[:300]})
            return True

        def route_study(self,method,path,owner,body):
            prefix='/api/study'
            if method=='GET':
                if path==prefix+'/modes':
                    return 200,[mode.metadata(key) for key,mode in modes.items()]
                if path==prefix+'/plans':
                    return 200,repo.plans(owner)
                if path==prefix+'/reports':
                    return 200,repo.reports(owner)
            if method=='POST':
                if path==prefix+'/validate':
                    plan=validate_design(body,modes)
                    runs=list(configurations(plan,modes[plan['mode']]))
                    return 200,{'count':len(runs),'configurations':runs}
                if path==prefix+'/plans':
                    return 201,repo.save(owner,validate_design(body,modes))
                if path==prefix+'/execute':
                    return self.run_study(owner,body)
                if path==prefix+'/compare':
                    first=repo.report(owner,self.identifier(body['first']))['body']
                    second=repo.report(owner,self.identifier(body['second']))['body']
                    return 200,compare_reports(first,second)
            match=re.fullmatch(prefix+r'/(plans|reports)/(\d{1,14})(?:/(notes|execute|replay|regression))?',path)
            if match:
                group,ident,suffix=match.groups()
                ident=int(ident)
                if group=='plans':
                    return self.plan_route(method,owner,ident,suffix,body)
                return self.report_route(method,owner,ident,suffix,body)
            raise LookupError('Unknown study endpoint')

        def identifier(self,value):
            if type(value) is not int or not 1<=value<10**14:
                raise ValueError('Invalid record ID')
            return value

        def run_study(self,owner,body,plan_id=None,version=None):
            if not SEMAPHORE.acquire(blocking=False):
                return 429,{'error':'Two studies are already running'}
            try:
                result=execute(body,modes)
                return 201,repo.save_report(owner,result,plan_id,version)
            finally:
                SEMAPHORE.release()

        def plan_route(self,method,owner,ident,suffix,body):
            if method=='GET' and suffix is None:
                return 200,repo.plan(owner,ident)
            if method=='PUT' and suffix is None:
                revision=self.identifier(body['version'])
                return 200,repo.revise(owner,ident,revision,validate_design(body['body'],modes))
            if method=='DELETE' and suffix is None:
                repo.delete(owner,'study_plans',ident)
                return 200,{'deleted':True}
            if method=='POST' and suffix=='execute':
                saved=repo.plan(owner,ident)
                return self.run_study(owner,saved['body'],ident,saved['version'])
            raise LookupError('Unknown plan operation')

        def report_route(self,method,owner,ident,suffix,body):
            if method=='GET' and suffix is None:
                return 200,repo.report(owner,ident)
            if method=='DELETE' and suffix is None:
                repo.delete(owner,'study_reports',ident)
                return 200,{'deleted':True}
            if method=='POST' and suffix=='notes':
                return 200,repo.note(owner,ident,body['text'])
            if method=='POST' and suffix=='replay':
                report=repo.report(owner,ident)['body']
                return 200,replay(report,body['index'],modes)
            if method=='POST' and suffix=='regression':
                report=repo.report(owner,ident)['body']
                return 200,regression(report,body['rules'],modes)
            raise LookupError('Unknown report operation')

        def do_GET(self):
            if not self.study_dispatch('GET'):
                super().do_GET()

        def do_POST(self):
            if not self.study_dispatch('POST'):
                super().do_POST()

        def do_PUT(self):
            if not self.study_dispatch('PUT'):
                self.send_error(405)

        def do_DELETE(self):
            if not self.study_dispatch('DELETE'):
                method=getattr(super(),'do_DELETE',None)
                if method is None:
                    self.send_error(405)
                else:
                    method()

    return StudyHandler
