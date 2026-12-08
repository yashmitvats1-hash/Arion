"""Task 7: policy boundary vs capability sandbox for traversal/symlink cases."""
import json
import arion
from arion.orchestration.authz import RelativePathBoundary
from arion.state.locks import canonical_resource
print("TREE:", arion.__file__)
b = RelativePathBoundary()
CASES = [
    ("plain relative",            "notes.txt",              True),
    ("subdir",                    "docs/design.md",         True),
    ("internal dotdot",           "sub/../notes.txt",       True),
    ("trailing dotdot inside",    "a/../notes.txt",         True),
    ("leading dotdot",            "../outside.txt",         False),
    ("nested escape",             "docs/../../outside.txt", False),
    ("absolute",                  "/etc/passwd",            False),
    ("absolute-ish double slash", "//etc/passwd",           False),
    ("empty",                     "",                       False),
    ("dot",                       ".",                      True),
    ("dotdot",                    "..",                     False),
    ("backslash traversal",       "..\\outside.txt",        True),   # POSIX: literal name
    ("null byte",                 "notes.txt\x00.txt",      True),
    ("unicode dotdot",            "../\u2024\u2024/x",      False),
    ("windows drive",             "C:\\Windows\\x",         True),   # POSIX: relative name
]
print(f"{'CASE':28}{'PATH':30}{'policy.allows':16}{'expect':10}{'VERDICT'}")
print("-"*104)
bad=0
for label, path, expect in CASES:
    try: got = b.allows(path)
    except Exception as e: got = f"ERR:{type(e).__name__}"
    verdict = "OK" if got==expect else "MISMATCH"
    if got!=expect: bad+=1
    print(f"{label:28}{path[:29]:30}{str(got):16}{str(expect):10}{verdict}")
print(f"\nMISMATCHES: {bad}")

print("\n=== canonical_resource() collisions ===")
pairs = [
    ("a/../notes.txt","notes.txt"), ("./notes.txt","notes.txt"),
    ("docs//design.md","docs/design.md"), ("sub/../notes.txt","notes.txt"),
]
for a,bb in pairs:
    ca=canonical_resource("filesystem:path",a); cb=canonical_resource("filesystem:path",bb)
    print(f"  {a!r:22} -> {ca!r:20} | {bb!r:20} -> {cb!r:20} | collide={ca==cb}")
