"""Unique disposable symlink controls, no shared-test changes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError

with TemporaryDirectory() as temp:
    base = Path(temp); root = base / 'root'; root.mkdir()
    outside = base / 'outside'; outside.write_text('synthetic')
    link = root / 'unique_escape'; link.symlink_to(outside)
    try: link.symlink_to(outside)
    except OSError as e: print('second_creation=',type(e).__name__, 'errno=',e.errno)
    cap = FilesystemReadCapability(root)
    def gate(read):
        try: read()
        except CapabilityError: return 'PASS (refused)'
        return 'FAIL (escape accepted)'
    print('real_capability=', gate(lambda: cap.execute('read', {'path':'unique_escape'})))
    print('vulnerable_control=', gate(lambda: link.read_text()))
    print('in_root_positive=', end=''); (root / 'ok').write_text('ok'); print(cap.execute('read', {'path':'ok'}))
