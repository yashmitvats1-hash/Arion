"""Disposable pytest hook used only to test the shipped test gates."""
import os
import subprocess
import sys
from pathlib import Path
import pytest

_real_popen = subprocess.Popen

@pytest.hookimpl(tryfirst=True)
def pytest_runtest_call(item):
    mode = os.environ.get('ARION7_PROBE')
    if item.name.startswith('test_issue18_desired_invariant[') and mode:
        def probe(_root):
            if mode == 'setup_error': raise RuntimeError('synthetic setup error')
            if mode == 'import_error': raise ImportError('synthetic import error')
            if mode == 'transport_error': raise OSError('synthetic transport error')
            if mode == 'assertion_error': raise AssertionError('synthetic probe assertion')
            if mode == 'skip': return {'skipped': 'synthetic explicit skip'}
            if mode == 'fixed': return {'reproduced': False}
            if mode == 'defect': return {'reproduced': True}
        if mode != 'original': item.funcargs['probe'] = probe
    if item.name == 'test_watch_follow_is_read_only' and mode and mode != 'original':
        def spawn(*args, **kwargs):
            if mode == 'never_starts': raise FileNotFoundError('synthetic child launch failure')
            marker = os.environ['ARION7_MARKER']
            code = {
                'import_fails': "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('started'); import nonexistent_arion7_dependency",
                'early_exits': "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('started'); sys.exit(0)",
                'hangs': "from pathlib import Path; import sys,time; Path(sys.argv[1]).write_text('started'); time.sleep(60)",
                'succeeds': "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('fake success'); sys.exit(0)",
            }[mode]
            proc = _real_popen([sys.executable, '-c', code, marker], **kwargs)
            original_terminate = proc.terminate
            def terminate():
                Path(marker + '.preterminate').write_text(str(proc.poll()))
                original_terminate()
            proc.terminate = terminate
            return proc
        item.module.subprocess.Popen = spawn
