# Agent 18 — Security & Reliability Red-Team Report

**Date:** 2026-12-05  
**Baseline Branch / SHA:** `arena/c30ecd6a-arion` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`  
**Coordination SHA:** `621d3e6eb074811f612563b715a684a7233fbea5` (`coordination/30-agent-work-orders-2026-12-05`)  
**Role:** Independent Adversarial Auditor (read-only / isolated repros; zero production code modified)

---

## 1. Severity-Ranked Findings

### [HIGH] F-01: `FilesystemWriteCapability` Allows Overwriting `.git/` Metadata Inside Sandbox
- **Target:** `arion/capabilities/write.py` (`FilesystemWriteCapability.execute("write", ...)`)
- **Precondition:** A writable sandbox directory containing a `.git/` directory (such as Arion's own workspace).
- **Reproducer:**
  ```python
  writer = FilesystemWriteCapability(sandbox)
  writer.execute("write", {"path": ".git/config", "content": "[core]\n\tbare = true\n"})
  ```
- **Observed Result:** `{'written': True, 'path': '.git/config', 'canonical_path': '.../.git/config', 'size': 20}`
- **Expected Result:** Fail-closed `CapabilityError` blocking writes to `.git/` metadata.
- **Impact:** Arbitrary `.git/config` or `.git/hooks/*` modification inside the sandboxed repo.
- **Regression Test Proposal:** Add a permanent test asserting `FilesystemWriteCapability` and `FilesystemAppendCapability` reject paths whose resolved components include `.git`.

### [MEDIUM] F-02: `HttpGetCapability` Returns HTTP 500 Without Raising, Requiring Authoritative Status Verification
- **Target:** `arion/capabilities/http.py` (`HttpGetCapability.execute("get", ...)`)
- **Precondition:** Upstream returns HTTP `500` with a syntactically valid JSON body (`{"error": "db down"}`).
- **Observed Result:** Returns `{'status': 500, 'headers': {'content-type': 'application/json'}, 'body': '{"error": "db down"}'}` cleanly.
- **Impact:** Any downstream verification policy (e.g., `schema_keys` checking for `body` or `status`) that does not enforce `200 <= status < 300` will treat an HTTP 500 error as `SUCCEEDED`.
- **Regression Test Proposal:** Verify `PlanValidator` / verification layer rejects `status >= 400` even when `body` is valid JSON.

---

## 2. Negative Controls (Containment Verified)

| Control Tested | Target | Observed Result |
| :--- | :--- | :--- |
| **Symlink escape (`read`)** | `arion/capabilities/filesystem.py` | **BLOCKED:** `CapabilityError: path escapes sandbox: 'escape_link.txt'` |
| **Symlink escape (`search`)** | `arion/capabilities/search.py` | **BLOCKED:** Returns `[]` (symlink excluded) |
| **FIFO substitution (`read`)** | `arion/capabilities/filesystem.py` | **BLOCKED:** `CapabilityError: not a file: 'my_fifo'` |
| **Cross-origin HTTP redirect** | `arion/capabilities/http.py` | **BLOCKED:** Returns `status: 302, body: ''` without following redirect to `evil.com` |

---

## 3. Residual Risk Assessment
- **Environment Limitation:** `pytest` is not installed in `/usr/bin/python3` in this sandbox (`No module named pytest`), so full-suite `pytest` execution and engine-level `run_goal` concurrency/crash tests remain blocked locally.
- **Residual Risk:** Until `.git/` write protection is enforced in `write.py`/`append.py` and authoritative HTTP status verification is enforced in the verification layer, sandboxed repo integrity and HTTP-error false-success remain exposed.
