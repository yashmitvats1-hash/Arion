import importlib.util, subprocess, sys
spec = importlib.util.spec_from_file_location('test_lock_fairness_subprocess', 'tests/test_lock_fairness_subprocess.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
mode = sys.argv[1]
code = {'silent': 'import time; time.sleep(5)', 'dead': 'pass', 'responsive': 'print("{\\"ok\\": true}", flush=True)'}[mode]
p = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
print('start', mode, flush=True)
try: print('result', m._read_json(p, timeout=0.2), flush=True)
except Exception as e: print('exception', type(e).__name__, str(e), flush=True)
finally:
    p.terminate()
    p.wait(timeout=2)
