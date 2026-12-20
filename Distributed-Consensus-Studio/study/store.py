"""SQLite-backed saved study plans, runs, notes and retention management."""
from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3
import json
from .design import canonical, valid_name

class Conflict(ValueError):
    pass

def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

class Repository:
    def __init__(self,path):
        self.path=path

    @contextmanager
    def transaction(self):
        conn=sqlite3.connect(self.path,timeout=10)
        conn.row_factory=sqlite3.Row
        try:
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('BEGIN IMMEDIATE')
            self.initialize(conn)
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self,db):
        db.execute("""CREATE TABLE IF NOT EXISTS study_plans(
            id INTEGER PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL,
            body TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, created TEXT NOT NULL,
            updated TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS study_reports(
            id INTEGER PRIMARY KEY, owner TEXT NOT NULL,
            plan_id INTEGER REFERENCES study_plans(id) ON DELETE SET NULL,
            plan_version INTEGER, title TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS study_notes(
            id INTEGER PRIMARY KEY, report_id INTEGER NOT NULL REFERENCES study_reports(id) ON DELETE CASCADE,
            body TEXT NOT NULL, created TEXT NOT NULL)""")
        db.execute('CREATE INDEX IF NOT EXISTS study_plans_owner ON study_plans(owner,id DESC)')
        db.execute('CREATE INDEX IF NOT EXISTS study_reports_owner ON study_reports(owner,id DESC)')
        db.execute('CREATE INDEX IF NOT EXISTS study_notes_report ON study_notes(report_id,id)')

    def _row(self,db,table,owner,ident):
        if table not in ('study_plans','study_reports'):
            raise ValueError('Unknown entity')
        row=db.execute(f'SELECT * FROM {table} WHERE id=? AND owner=?',(ident,owner)).fetchone()
        if row is None:
            raise LookupError('Saved record unavailable')
        return row

    def plans(self,owner):
        with self.transaction() as db:
            return [dict(row) for row in db.execute(
                'SELECT id,title,version,created,updated FROM study_plans WHERE owner=? ORDER BY id DESC',(owner,))]

    def plan(self,owner,ident):
        with self.transaction() as db:
            row=dict(self._row(db,'study_plans',owner,ident))
        row.pop('owner')
        row['body']=json.loads(row['body'])
        return row

    def save(self,owner,body):
        with self.transaction() as db:
            if db.execute('SELECT count(*) FROM study_plans WHERE owner=?',(owner,)).fetchone()[0]>=100:
                raise ValueError('Saved plan limit reached')
            stamp=timestamp()
            ident=db.execute('INSERT INTO study_plans(owner,title,body,created,updated) VALUES(?,?,?,?,?)',
                             (owner,body['title'],canonical(body),stamp,stamp)).lastrowid
        return self.plan(owner,ident)

    def revise(self,owner,ident,version,body):
        with self.transaction() as db:
            row=self._row(db,'study_plans',owner,ident)
            if row['version']!=version:
                raise Conflict('Plan changed; reload before editing')
            db.execute('UPDATE study_plans SET body=?,title=?,version=version+1,updated=? WHERE id=?',
                       (canonical(body),body['title'],timestamp(),ident))
        return self.plan(owner,ident)

    def reports(self,owner):
        with self.transaction() as db:
            return [dict(row) for row in db.execute(
                'SELECT id,title,plan_id,plan_version,created FROM study_reports WHERE owner=? ORDER BY id DESC',(owner,))]

    def report(self,owner,ident):
        with self.transaction() as db:
            row=dict(self._row(db,'study_reports',owner,ident))
            notes=db.execute('SELECT id,body,created FROM study_notes WHERE report_id=? ORDER BY id',(ident,)).fetchall()
        row.pop('owner')
        row['body']=json.loads(row['body'])
        row['notes']=[dict(note) for note in notes]
        return row

    def save_report(self,owner,report,plan_id=None,version=None):
        encoded=canonical(report)
        if len(encoded.encode())>4_000_000:
            raise ValueError('Report exceeds storage limit')
        with self.transaction() as db:
            if plan_id is not None:
                self._row(db,'study_plans',owner,plan_id)
            size=db.execute('SELECT count(*),coalesce(sum(length(body)),0) FROM study_reports WHERE owner=?',(owner,)).fetchone()
            if size[0]>=80 or size[1]+len(encoded)>20_000_000:
                raise ValueError('Saved report storage limit reached; delete old reports')
            ident=db.execute('INSERT INTO study_reports(owner,plan_id,plan_version,title,body,created) VALUES(?,?,?,?,?,?)',
                (owner,plan_id,version,report['plan']['title'],encoded,timestamp())).lastrowid
        return self.report(owner,ident)

    def note(self,owner,ident,body):
        text=valid_name(body,2000)
        with self.transaction() as db:
            self._row(db,'study_reports',owner,ident)
            if db.execute('SELECT count(*) FROM study_notes WHERE report_id=?',(ident,)).fetchone()[0]>=100:
                raise ValueError('Note limit reached')
            db.execute('INSERT INTO study_notes(report_id,body,created) VALUES(?,?,?)',(ident,text,timestamp()))
        return self.report(owner,ident)

    def delete(self,owner,table,ident):
        with self.transaction() as db:
            self._row(db,table,owner,ident)
            db.execute(f'DELETE FROM {table} WHERE owner=? AND id=?',(owner,ident))
