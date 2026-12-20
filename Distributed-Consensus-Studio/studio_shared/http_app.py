"""Shared HTTP and SQLite infrastructure for five simulator dashboards."""
from contextlib import contextmanager, closing
from dataclasses import dataclass
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler
import json
import re
import secrets
import sqlite3
from pathlib import Path

ASSETS = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/app.js': ('app.js', 'application/javascript'),
    '/style.css': ('style.css', 'text/css'),
}

@dataclass(frozen=True)
class Settings:
    root: Path
    table: str
    request_limit: int
    invalid_message: str
    shared_styles: bool = False

    def __post_init__(self):
        if self.table not in ('runs', 'experiments'):
            raise ValueError('Unsupported history table')

def open_connection(path, table):
    """Create or migrate the established history schema; table names are whitelisted."""
    if table not in ('runs', 'experiments'):
        raise ValueError('Invalid history table')
    db = sqlite3.connect(path, timeout=10)
    try:
        with db:
            db.execute(f'CREATE TABLE IF NOT EXISTS {table}(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, result TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)')
            db.execute(f'CREATE INDEX IF NOT EXISTS {table}_owner_id ON {table}(owner,id DESC)')
    except BaseException:
        db.close()
        raise
    return db

@contextmanager
def connection(path, table):
    with closing(open_connection(path, table)) as db:
        with db:
            yield db

class History:
    """Repository preserving the existing schema and session-owned API."""
    def __init__(self, db_path, table):
        self.db_path = db_path
        self.table = table

    def list(self, owner):
        with connection(self.db_path(), self.table) as db:
            rows = db.execute(f'SELECT id,created FROM {self.table} WHERE owner=? ORDER BY id DESC LIMIT 50',(owner,)).fetchall()
        return [dict(id=i,created=t) for i,t in rows]

    def get(self, owner, ident):
        with connection(self.db_path(), self.table) as db:
            row = db.execute(f'SELECT result FROM {self.table} WHERE owner=? AND id=?',(owner,ident)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, owner, result):
        with connection(self.db_path(), self.table) as db:
            db.execute(f'INSERT INTO {self.table}(owner,result) VALUES(?,?)',(owner,json.dumps(result,allow_nan=False)))
            db.execute(f'DELETE FROM {self.table} WHERE owner=? AND id NOT IN (SELECT id FROM {self.table} WHERE owner=? ORDER BY id DESC LIMIT 50)',(owner,owner))

    def delete(self, owner, ident):
        with connection(self.db_path(), self.table) as db:
            return bool(db.execute(f'DELETE FROM {self.table} WHERE owner=? AND id=?',(owner,ident)).rowcount)

def make_handler(settings, db_path, simulate, compare):
    history = History(db_path, settings.table)

    class Handler(BaseHTTPRequestHandler):
        def session(self):
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get('Cookie',''))
                token = cookie['studio'].value
                if re.fullmatch('[a-f0-9]{64}',token):
                    return token
            except (KeyError, CookieError, ValueError):
                pass
            self.new_token = secrets.token_hex(32)
            return self.new_token

        def send(self,status,body,mime='application/json'):
            if mime == 'application/json':
                body = json.dumps(body,allow_nan=False).encode()
            self.send_response(status)
            headers = {'Content-Type':mime,'Content-Length':str(len(body)),
                       'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                       'X-Frame-Options':'DENY','Referrer-Policy':'no-referrer',
                       'Content-Security-Policy':"default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"}
            for key,value in headers.items():
                self.send_header(key,value)
            if getattr(self,'new_token',None):
                self.send_header('Set-Cookie',f'studio={self.new_token}; HttpOnly; SameSite=Strict; Path=/')
            self.end_headers()
            self.wfile.write(body)

        def allowed(self,write=True):
            port = self.server.server_port
            host = self.headers.get('Host')
            if host not in (f'127.0.0.1:{port}',f'localhost:{port}'):
                return False
            return not write or (self.headers.get('Origin') in (None,'http://'+host)
                                 and self.headers.get('Sec-Fetch-Site')!='cross-site')

        def do_GET(self):
            if not self.allowed(False):
                return self.send(403,{'error':'Invalid host'})
            owner = self.session()
            if self.path in ASSETS:
                name,mime = ASSETS[self.path]
                body = (settings.root/'static'/name).read_bytes()
                if name == 'style.css' and settings.shared_styles:
                    body = Path(__file__).with_name('dashboard.css').read_bytes() + b'\n' + body
                return self.send(200,body,mime)
            if self.path == '/api/history':
                return self.send(200,history.list(owner))
            match = re.fullmatch(r'/api/history/(\d{1,18})',self.path)
            if match:
                result = history.get(owner,int(match[1]))
                if result is not None:
                    return self.send(200,result)
            return self.send(404,{'error':'Not found'})

        def do_POST(self):
            if not self.allowed(True):
                return self.send(403,{'error':'Origin or host rejected'})
            owner = self.session()
            if self.path not in ('/api/run','/api/compare'):
                return self.send(404,{'error':'Not found'})
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= settings.request_limit:
                    return self.send(413,{'error':'Request size rejected'})
                if self.headers.get_content_type() != 'application/json':
                    return self.send(415,{'error':'JSON required'})
                data = json.loads(self.rfile.read(length))
                if self.path == '/api/compare':
                    return self.send(200,compare(data))
                result = simulate(data)
                history.save(owner,result)
                return self.send(200,result)
            except (ValueError,TypeError,OverflowError):
                return self.send(400,{'error':settings.invalid_message})

        def do_DELETE(self):
            if not self.allowed(True):
                return self.send(403,{'error':'Origin or host rejected'})
            owner = self.session()
            match = re.fullmatch(r'/api/history/(\d{1,18})',self.path)
            if not match:
                return self.send(404,{'error':'Not found'})
            deleted = history.delete(owner,int(match[1]))
            return self.send(200 if deleted else 404,{'deleted':deleted})

    return Handler
