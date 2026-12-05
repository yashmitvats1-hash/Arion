import sys, pathlib, tempfile, traceback
sys.path.insert(0, ".")
import arion.orchestration.engine as eng

orig = eng.ArionEngine._lock_is_active
errors = []

def patched(self, resource_kind, resource):
    if self.mutation_lock_store is None or not resource_kind or not resource:
        return False
    now = self._lock_now()
    try:
        return any(
            lock.resource_kind == resource_kind
            and lock.resource == resource
            and lock.expires_at > now
            for lock in self.mutation_lock_store.list(resource_kind=resource_kind,
                                                      resource=resource)
        )
    except Exception as exc:
        errors.append((resource_kind, resource, repr(exc)))
        return True

eng.ArionEngine._lock_is_active = patched
import tests.test_concurrency_model as t

runs = int(sys.argv[1]) if len(sys.argv) > 1 else 20
fails = 0
for i in range(runs):
    with tempfile.TemporaryDirectory() as d:
        try:
            t.test_crash_mid_flight_restart_resumes_without_duplicate(pathlib.Path(d))
        except BaseException as exc:
            fails += 1
            print("FAIL", i, type(exc).__name__, str(exc)[:160])
print("runs", runs, "fails", fails, "lock_is_active_errors", len(errors))
for e in errors[:5]:
    print("  ", e)
