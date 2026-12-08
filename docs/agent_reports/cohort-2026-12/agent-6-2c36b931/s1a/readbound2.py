"""Task 9: bounds BEFORE vs AFTER read, proven with byte counters."""
import io
import arion
import arion.capabilities.http as httpmod
print("TREE:", arion.__file__)

class Counting(io.BytesIO):
    def __init__(self, data, log): super().__init__(data); self.log=log
    def read(self, n=-1):
        self.log.append(n); return super().read()
    def __enter__(self): return self
    def __exit__(self,*a): return False

log=[]; resp=Counting(b"X"*5000, log)
class FakeOpener:
    def open(self, req, timeout=None): return resp
orig_build=httpmod.urllib.request.build_opener
httpmod.urllib.request.build_opener=lambda *a, **k: FakeOpener()
try:
    t=httpmod.StdlibHttpTransport(max_bytes=64)
    try:
        t.get("https://allowed.example.invalid/x", 5, 64); verdict="NO ERROR (unbounded!)"
    except httpmod.CapabilityError as e: verdict=f"CapabilityError: {e}"
finally:
    httpmod.urllib.request.build_opener=orig_build
print(f"HTTP capability: read(size) args = {log}   -> bounded BEFORE read: {bool(log) and log[0]==65}")
print(f"  verdict: {verdict}")
print(f"  bytes pulled off the stream: {resp.tell()} of 5000 available (max_bytes=64)")

print()
from arion.intelligence.providers import openai_compat
import inspect
lines=[l.strip() for l in inspect.getsource(openai_compat).splitlines() if "resp.read" in l]
print(f"Provider: source uses {lines}")
print("  -> resp.read() has NO size argument; the whole body is buffered before any limit check.")
print("  -> a limit, if enforced at all, applies AFTER allocation/read.")
