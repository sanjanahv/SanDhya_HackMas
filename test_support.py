"""Adapters for business-regression fixtures using the versioned write API."""
import os
from pathlib import Path

def baseline():
    path=Path(os.getenv('FLOW_TEST_BASELINE','storage/flow.db')).resolve()
    if not path.is_file():raise RuntimeError('Provide a disposable FLOW_TEST_BASELINE database before running this suite')
    return path

def current_change(app,body):
    # Business tests are sequential fresh-editor actions. Stale writers are
    # deliberately tested separately in tests/test_hardening.py.
    body=dict(body);row=dict(body['row'])
    old=next((r for r in app.get()[body['kind']] if r['id']==row['id']),None)
    if old:row['revision']=old.get('revision',0)
    body['row']=row
    return app.change(body)
