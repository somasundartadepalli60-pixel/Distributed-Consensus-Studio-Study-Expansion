"""Local entry point; shared HTTP and database implementation."""
import os
import sys
from pathlib import Path
from http.server import ThreadingHTTPServer
from engine import simulate, compare

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from studio_shared.http_app import Settings, make_handler, connection

DB = Path(os.environ.get('CONSENSUS_DB', str(ROOT / 'experiments.sqlite3')))
SETTINGS = Settings(ROOT, 'runs', 32768, 'Invalid cluster configuration. Check policy and numeric ranges.', shared_styles=True)


def connect():
    return connection(DB, SETTINGS.table)


Handler = make_handler(SETTINGS, lambda: DB, simulate, compare)

# Extend the established server with an isolated experiment workbench.
from study.http import attach
from study_modes import MODES as STUDY_MODES
import os as _study_os

Handler = attach(Handler, STUDY_MODES, ROOT,
                 Path(_study_os.environ.get('STUDY_DB', str(ROOT / 'studies.sqlite3'))))

if __name__ == '__main__':
    print('Distributed Consensus Studio' + ': http://127.0.0.1:8000')
    ThreadingHTTPServer(('127.0.0.1', 8000), Handler).serve_forever()
