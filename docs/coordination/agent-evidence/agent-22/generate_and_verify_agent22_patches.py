#!/usr/bin/env python3
"""Agent 22 — Reproducible HTTP & Verification Hardening Patch Generator / Applier.

Owned exclusively by Agent 22 (`docs/coordination/agent-evidence/agent-22/`).
Does NOT touch workspace `arion/**` unless explicitly invoked with `--apply <target_dir>`.

Supports both:
  1. `pr30-base`: `PR #30 @ 97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` and
     Appendix E Step 1 canonical base `d03f4b02d8dc68efe589f5f86d23d4f84091a235`
     (identical `arion/` tree `906776843295cac07afa3b498dbe8af851086911`).
  2. `candidate-e0905fd`: Agent 6's published Round 4 candidate lineage tip
     `e0905fdc2b150a281cc38bd8b23dd1671e330061` (and PR #62 head
     `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`, `arion/` tree
     `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`).

Usage:
  # Check which lineage a target checkout matches (read-only):
  python3 docs/coordination/agent-evidence/agent-22/generate_and_verify_agent22_patches.py --detect /path/to/checkout

  # Apply the minimal two-file patch (`arion/capabilities/http.py` + `arion/orchestration/engine.py`):
  python3 docs/coordination/agent-evidence/agent-22/generate_and_verify_agent22_patches.py --apply /path/to/checkout

  # Apply minimal two-file patch + optional schema/registry/outcomes companion (`e0905fd` lineage):
  python3 docs/coordination/agent-evidence/agent-22/generate_and_verify_agent22_patches.py --apply /path/to/checkout --with-companion
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HTTP_OLD_IMPORTS = """from __future__ import annotations

import urllib.error
import urllib.request"""

HTTP_NEW_IMPORTS = """from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request"""

HTTP_OLD_TRANSPORT = """    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None  # never auto-follow; the capability handles redirects

        opener = urllib.request.build_opener(NoRedirect)
        request = urllib.request.Request(url, method="GET", headers={"User-Agent": "Arion/0.1"})
        try:
            with opener.open(request, timeout=timeout) as resp:
                data = resp.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise CapabilityError("response exceeded max_bytes")
                return HttpResponse(
                    status=resp.status,
                    headers={k: v for k, v in resp.headers.items()},
                    body=data.decode("utf-8", errors="replace"),
                )
        except urllib.error.HTTPError as exc:
            data = exc.read(max_bytes + 1)
            return HttpResponse(status=exc.code, headers={k: v for k, v in exc.headers.items()},
                                body=data.decode("utf-8", errors="replace"))
        except CapabilityError:
            raise
        except Exception as exc:
            raise CapabilityError(f"http get failed: {exc}") from exc"""

HTTP_NEW_TRANSPORT = """    @staticmethod
    def _decode_body(data: bytes, headers: dict[str, str], *, strict_text: bool) -> str:
        ctype = ""
        for k, v in headers.items():
            if isinstance(k, str) and k.strip().lower() == "content-type" and isinstance(v, str):
                ctype = v
                break
        charset = "utf-8"
        for part in ctype.split(";")[1:]:
            if "=" in part:
                pname, pval = part.split("=", 1)
                if pname.strip().lower() == "charset" and pval.strip():
                    charset = pval.strip().strip('"').strip("'")
                    break
        if not strict_text:
            try:
                return data.decode(charset, errors="replace")
            except LookupError:
                return data.decode("utf-8", errors="replace")
        try:
            return data.decode(charset, errors="strict")
        except (UnicodeDecodeError, LookupError) as exc:
            raise CapabilityError(f"response body failed text decoding ({charset}): {exc}") from exc

    @staticmethod
    def _declared_unencoded_length(headers: dict[str, str]) -> int | None:
        has_encoding = False
        raw_len: str | None = None
        for k, v in headers.items():
            if not isinstance(k, str) or not isinstance(v, str):
                continue
            lk = k.strip().lower()
            if lk == "content-encoding" and v.strip().lower() not in ("", "identity"):
                has_encoding = True
            elif lk == "content-length":
                raw_len = v.strip()
        if has_encoding or raw_len is None:
            return None
        try:
            parsed = int(raw_len)
        except ValueError as exc:
            raise CapabilityError(f"malformed Content-Length header: {raw_len!r}") from exc
        if parsed < 0:
            raise CapabilityError(f"negative Content-Length header: {parsed}")
        return parsed

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None  # never auto-follow; the capability handles redirects

        opener = urllib.request.build_opener(NoRedirect)
        request = urllib.request.Request(url, method="GET", headers={"User-Agent": "Arion/0.1"})
        try:
            with opener.open(request, timeout=timeout) as resp:
                headers = {k: v for k, v in resp.headers.items()}
                declared_len = self._declared_unencoded_length(headers)
                if declared_len is not None and declared_len > max_bytes:
                    raise CapabilityError("response exceeded max_bytes")
                try:
                    data = resp.read(max_bytes + 1)
                except http.client.IncompleteRead as exc:
                    raise CapabilityError(
                        f"truncated HTTP response: read {len(exc.partial)} bytes before premature EOF"
                    ) from exc
                if len(data) > max_bytes:
                    raise CapabilityError("response exceeded max_bytes")
                if declared_len is not None and len(data) < declared_len:
                    raise CapabilityError(
                        f"truncated HTTP response: Content-Length {declared_len}, got {len(data)} bytes"
                    )
                strict_text = 200 <= int(resp.status) < 300
                return HttpResponse(
                    status=resp.status,
                    headers=headers,
                    body=self._decode_body(data, headers, strict_text=strict_text),
                )
        except urllib.error.HTTPError as exc:
            headers = {k: v for k, v in exc.headers.items()}
            data = exc.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise CapabilityError("response exceeded max_bytes")
            return HttpResponse(
                status=exc.code,
                headers=headers,
                body=self._decode_body(data, headers, strict_text=False),
            )
        except CapabilityError:
            raise
        except Exception as exc:
            raise CapabilityError(f"http get failed: {exc}") from exc"""

HTTP_OLD_POST_LOOP = """        if len((resp.body or "").encode("utf-8")) > self.max_bytes:
            raise CapabilityError("response exceeded max_bytes")
        url_presentation = present_resource("url", current)"""

HTTP_NEW_POST_LOOP = """        if not isinstance(resp.body, str):
            raise CapabilityError("HTTP response body must be a string")
        if len(resp.body.encode("utf-8")) > self.max_bytes:
            raise CapabilityError("response exceeded max_bytes")
        if 200 <= int(resp.status) < 300:
            self._validate_success_payload(initial_url=url, final_url=current, resp=resp)
        url_presentation = present_resource("url", current)"""

HTTP_OLD_VALIDATE_ANCHOR = """    def _validate_url(self, url: str) -> None:"""

HTTP_NEW_VALIDATE_ANCHOR = """    @staticmethod
    def _media_type(headers: dict[str, str] | None) -> str:
        for k, v in (headers or {}).items():
            if isinstance(k, str) and k.strip().lower() == "content-type" and isinstance(v, str):
                return v.split(";", 1)[0].strip().lower()
        return ""

    @classmethod
    def _validate_success_payload(
        cls, *, initial_url: str, final_url: str, resp: HttpResponse
    ) -> None:
        media_type = cls._media_type(resp.headers)
        is_json_media = media_type == "application/json" or media_type.endswith("+json")
        initial_path = (urlsplit(initial_url).path or "").lower()
        final_path = (urlsplit(final_url).path or "").lower()
        if final_url != initial_url:
            login_markers = ("/login", "/signin", "/sign-in", "/sso", "/auth", "/oauth")
            redirected_to_login_html = media_type in ("text/html", "application/xhtml+xml") and (
                initial_path.endswith(".json")
                or any(seg in final_path for seg in login_markers)
            )
            if redirected_to_login_html and not any(
                seg in initial_path for seg in login_markers
            ):
                raise CapabilityError(
                    f"HTTP redirect landed on unexpected HTML login/interstitial page: {final_path!r}"
                )
        if is_json_media:
            try:
                json.loads(resp.body)
            except ValueError as exc:
                raise CapabilityError(
                    f"HTTP 2xx response declared {media_type!r} but body is malformed JSON: {exc}"
                ) from exc

    def _validate_url(self, url: str) -> None:"""

ENGINE_PR30_OLD_VERIFY = """    def _verify(self, task: Task, step: PlanStep) -> bool:
        policy = step.verification.policy
        result = step.result or {}
        if policy == "non_empty":
            ok = bool(result)
            detail = {"policy": policy, "result": result is not None}
        elif policy == "schema_keys":
            keys = step.verification.args.get("keys", [])
            missing = [k for k in keys if k not in result]
            ok = not missing
            detail = {"policy": policy, "missing": missing}
        elif policy == "http_status_ok":
            # F04: the fetch succeeded only if the response status is inside
            # the accepted range (registry default: 2xx).  A 4xx/5xx answer
            # is a parsed response, not a successful fetch.
            status = result.get("status")
            low = step.verification.args.get("min", 200)
            high = step.verification.args.get("max", 299)
            ok = (
                isinstance(status, int) and not isinstance(status, bool)
                and isinstance(low, int) and isinstance(high, int)
                and low <= status <= high
            )
            detail = {"policy": policy, "status": status, "min": low, "max": high}"""

ENGINE_PR30_NEW_VERIFY = """    @staticmethod
    def _has_error_envelope(result: dict[str, Any], *, is_http_step: bool) -> str | None:
        if "ok" in result and result["ok"] is not True:
            return "observation declared non-True 'ok'"
        if "success" in result and result["success"] is not True:
            return "observation declared non-True 'success'"
        err = result.get("error")
        if err is not None and err is not False and err != "":
            return "observation carries non-empty 'error'"
        if is_http_step:
            status = result.get("status")
            if not isinstance(status, int) or isinstance(status, bool) or not (200 <= status <= 299):
                return f"HTTP status {status!r} is not 2xx"
        elif "status" in result:
            status = result.get("status")
            if isinstance(status, int) and not isinstance(status, bool) and status >= 400:
                return f"observation reports unsuccessful status {status}"
        return None

    def _verify(self, task: Task, step: PlanStep) -> bool:
        policy = step.verification.policy if step.verification else ""
        args = step.verification.args if (step.verification and isinstance(step.verification.args, dict)) else None
        raw_result = step.result
        if not isinstance(raw_result, dict):
            self._emit(
                "verification.failed",
                task_id=task.id,
                step_id=_step_id(step),
                success=False,
                detail={"policy": policy, "reason": "step result is not a dict"},
            )
            return False
        result = raw_result
        try:
            spec = self.registry.action_spec(step.capability, step.action)
        except Exception:
            spec = None
        is_http_step = step.capability == "http.get" or getattr(spec, "resource_kind", None) == "url"
        envelope_err = None if (
            policy == "http_status_ok"
            and "ok" not in result
            and "success" not in result
            and not result.get("error")
        ) else self._has_error_envelope(result, is_http_step=is_http_step)
        if envelope_err is not None:
            ok = False
            detail = {"policy": policy, "reason": envelope_err, "status": result.get("status")}
        elif args is None:
            ok = False
            detail = {"policy": policy, "error": "verification args must be a dict"}
        elif policy == "non_empty":
            ok = bool(result) and len(args) == 0
            detail = {"policy": policy, "result": result is not None}
        elif policy == "schema_keys":
            keys = args.get("keys")
            valid_keys = (
                set(args.keys()) == {"keys"}
                and isinstance(keys, list)
                and len(keys) > 0
                and all(isinstance(k, str) and bool(k.strip()) and k == k.strip() for k in keys)
            )
            if not valid_keys:
                ok = False
                detail = {"policy": policy, "error": "schema_keys requires non-empty normalized list[str] keys"}
            else:
                missing = [k for k in keys if k not in result]
                null_body = "body" in keys and result.get("body") is None
                ok = not missing and not null_body
                detail = {"policy": policy, "missing": missing}
                if null_body:
                    detail["reason"] = "body is None"
        elif policy == "http_status_ok":
            # F04: bounded 2xx policy; bool-as-int, widened ranges, and null bodies fail closed.
            status = result.get("status")
            low = args.get("min", 200)
            high = args.get("max", 299)
            valid_bounds = (
                set(args.keys()) <= {"min", "max"}
                and isinstance(low, int) and not isinstance(low, bool)
                and isinstance(high, int) and not isinstance(high, bool)
                and 200 <= low <= high <= 299
            )
            body_ok = ("body" not in result) or isinstance(result.get("body"), str)
            ok = (
                valid_bounds
                and isinstance(status, int) and not isinstance(status, bool)
                and low <= status <= high
                and body_ok
            )
            detail = {"policy": policy, "status": status, "min": low, "max": high}"""

ENGINE_CAND_OLD_CONTRADICTION = """        if result.get("error"):
            return "observation reports an error"
        status = result.get("status")"""

ENGINE_CAND_NEW_CONTRADICTION = """        if result.get("error"):
            return "observation reports an error"
        if "success" in result and result["success"] is not True:
            return "observation reports non-True 'success'"
        status = result.get("status")"""

ENGINE_CAND_OLD_STAGE_A = """        # Rule 0 - the capability's own declaration of failure.
        if result.get("ok") is False:
            ok = False
            detail["reason"] = "capability reported failure"
            detail["status"] = result.get("status")
        # Stage A - the declared policy (shape / executor self-consistency).
        elif policy == NO_EVIDENCE_POLICY:
            unverifiable = True
            ok = False
            detail["reason"] = "no verification evidence is declared for this step"
        elif policy == "non_empty":
            ok = bool(result)
            detail["result"] = result is not None
        elif policy == "schema_keys":
            keys = step.verification.args.get("keys", [])
            if (not isinstance(keys, list) or not keys
                    or not all(isinstance(k, str) and k for k in keys)):
                # A structural requirement that checks NOTHING is not a
                # requirement: an empty or malformed `keys` list would compute
                # `missing == []` and pass every observation, including an
                # error-shaped one. It is rejected, never honoured.
                unverifiable = True
                ok = False
                detail["reason"] = ("schema_keys declares no usable key: a "
                                    "requirement that checks nothing is not evidence")
            else:
                missing = [k for k in keys if k not in result]
                ok = not missing
                detail["missing"] = missing
        elif policy == "http_status_ok":
            # F04 / R21-C07: the fetch succeeded only if the response status is
            # inside the accepted range. A 4xx/5xx answer is a parsed response,
            # not a successful fetch, whatever the body looks like.
            status = result.get("status")
            low = step.verification.args.get("min", 200)
            high = step.verification.args.get("max", 299)
            ok = (
                isinstance(status, int) and not isinstance(status, bool)
                and isinstance(low, int) and not isinstance(low, bool)
                and isinstance(high, int) and not isinstance(high, bool)
                and low <= status <= high
            )
            detail.update({"status": status, "min": low, "max": high})"""

ENGINE_CAND_NEW_STAGE_A = """        raw_args = step.verification.args if step.verification is not None else None
        # Rule 0 - capability-declared failure or malformed boolean envelope (V-AUTH-2).
        if not isinstance(step.result, dict):
            ok = False
            detail["reason"] = "step result is not a dict"
        elif "ok" in result and result["ok"] is not True:
            ok = False
            unverifiable = result["ok"] is not False
            detail["reason"] = "capability reported failure" if result["ok"] is False else "capability reported non-True ok"
            detail["status"] = result.get("status")
        elif "success" in result and result["success"] is not True:
            ok = False
            unverifiable = result["success"] is not False
            detail["reason"] = "capability reported failure" if result["success"] is False else "capability reported non-True success"
            detail["status"] = result.get("status")
        elif not isinstance(raw_args, dict):
            unverifiable = True
            ok = False
            detail["reason"] = "verification args must be a dict"
        # Stage A - the declared policy (shape / executor self-consistency).
        elif policy == NO_EVIDENCE_POLICY:
            unverifiable = True
            ok = False
            detail["reason"] = "no verification evidence is declared for this step"
        elif policy == "non_empty":
            ok = bool(result) and len(raw_args) == 0
            detail["result"] = result is not None
        elif policy == "schema_keys":
            keys = raw_args.get("keys")
            if (set(raw_args.keys()) != {"keys"}
                    or not isinstance(keys, list) or not keys
                    or not all(isinstance(k, str) and bool(k.strip()) and k == k.strip() for k in keys)):
                # A structural requirement that checks NOTHING is not a
                # requirement: an empty, blank/whitespace, unnormalized, or
                # malformed `keys` list is rejected, never honoured.
                unverifiable = True
                ok = False
                detail["reason"] = ("schema_keys declares no usable key: a "
                                    "requirement that checks nothing is not evidence")
            else:
                missing = [k for k in keys if k not in result]
                null_body = "body" in keys and result.get("body") is None
                ok = not missing and not null_body
                detail["missing"] = missing
                if null_body:
                    detail["reason"] = "body is None"
        elif policy == "http_status_ok":
            # F04 / R21-C07: strict bounded 2xx policy; bool-as-int, widened
            # ranges, and null bodies fail closed.
            status = result.get("status")
            low = raw_args.get("min", 200)
            high = raw_args.get("max", 299)
            valid_bounds = (
                set(raw_args.keys()) <= {"min", "max"}
                and isinstance(low, int) and not isinstance(low, bool)
                and isinstance(high, int) and not isinstance(high, bool)
                and 200 <= low <= high <= 299
            )
            body_ok = ("body" not in result) or isinstance(result.get("body"), str)
            ok = (
                valid_bounds
                and isinstance(status, int) and not isinstance(status, bool)
                and low <= status <= high
                and body_ok
            )
            detail.update({"status": status, "min": low, "max": high})"""

PLAN_SCHEMA_CAND_OLD = """    if policy == "schema_keys":
        keys = args.get("keys")
        if not isinstance(keys, list) or not all(isinstance(k, str) and k for k in keys):
            raise PlanSchemaValidationError(f"{where}: policy 'schema_keys' requires args.keys as a list of strings")
        if not keys:
            # An empty key list verifies nothing; accepting it would let a
            # structurally perfect error response pass as success.
            raise PlanSchemaValidationError(
                f"{where}: policy 'schema_keys' requires a non-empty args.keys "
                "(a requirement that checks nothing is not a requirement)"
            )
    return VerificationPolicy(policy=policy, args=dict(args))"""

PLAN_SCHEMA_CAND_NEW = """    if policy == "schema_keys":
        if set(args.keys()) != {"keys"}:
            raise PlanSchemaValidationError(f"{where}: policy 'schema_keys' accepts only 'keys'")
        keys = args.get("keys")
        if not isinstance(keys, list) or not all(
            isinstance(k, str) and bool(k.strip()) and k == k.strip() for k in keys
        ):
            raise PlanSchemaValidationError(
                f"{where}: policy 'schema_keys' requires args.keys as a list of non-empty normalized strings"
            )
        if not keys:
            raise PlanSchemaValidationError(
                f"{where}: policy 'schema_keys' requires a non-empty args.keys "
                "(a requirement that checks nothing is not a requirement)"
            )
    elif policy == "http_status_ok":
        if not (set(args.keys()) <= {"min", "max"}):
            raise PlanSchemaValidationError(f"{where}: policy 'http_status_ok' accepts only 'min' and 'max'")
        low = args.get("min", 200)
        high = args.get("max", 299)
        if (
            not isinstance(low, int) or isinstance(low, bool)
            or not isinstance(high, int) or isinstance(high, bool)
            or not (200 <= low <= high <= 299)
        ):
            raise PlanSchemaValidationError(
                f"{where}: policy 'http_status_ok' requires integer bounds satisfying 200 <= min <= max <= 299"
            )
    return VerificationPolicy(policy=policy, args=dict(args))"""

REGISTRY_CAND_OLD = """    if policy == "schema_keys":
        keys = args.get("keys") if isinstance(args, dict) else None
        return (isinstance(keys, list) and bool(keys)
                and all(isinstance(k, str) and k for k in keys))
    return True"""

REGISTRY_CAND_NEW = """    if policy == "schema_keys":
        if not isinstance(args, dict) or set(args.keys()) != {"keys"}:
            return False
        keys = args.get("keys")
        return (
            isinstance(keys, list)
            and bool(keys)
            and all(isinstance(k, str) and bool(k.strip()) and k == k.strip() for k in keys)
        )
    if policy == "http_status_ok":
        if not isinstance(args, dict) or not (set(args.keys()) <= {"min", "max"}):
            return False
        low = args.get("min", 200)
        high = args.get("max", 299)
        return (
            isinstance(low, int) and not isinstance(low, bool)
            and isinstance(high, int) and not isinstance(high, bool)
            and 200 <= low <= high <= 299
        )
    return True"""

OUTCOMES_CAND_OLD = """def upstream_error(step: PlanStep) -> bool:
    \"\"\"True when an HTTP fetch returned an unsuccessful status.

    A well-shaped response with a 4xx/5xx status is not a successful fetch,
    whatever shape policy passed (R21-C07).
    \"\"\"
    if step.capability != "http.get":
        return False
    status = (step.result or {}).get("status")
    return isinstance(status, int) and not isinstance(status, bool) and not (200 <= status < 300)"""

OUTCOMES_CAND_NEW = """def upstream_error(step: PlanStep) -> bool:
    \"\"\"True when a step observation reports an error envelope or non-2xx HTTP status.\"\"\"
    result = step.result
    if not isinstance(result, dict):
        return False
    if result.get("ok") is False or result.get("success") is False:
        return True
    if result.get("error"):
        return True
    status = result.get("status")
    if step.capability == "http.get":
        return not isinstance(status, int) or isinstance(status, bool) or not (200 <= status < 300)
    return isinstance(status, int) and not isinstance(status, bool) and status >= 400"""


def detect_lineage(root: Path) -> str:
    http_src = (root / "arion/capabilities/http.py").read_text(encoding="utf-8")
    eng_src = (root / "arion/orchestration/engine.py").read_text(encoding="utf-8")
    if "_validate_success_payload" in http_src:
        return "already-patched"
    if ENGINE_CAND_OLD_STAGE_A in eng_src and ENGINE_CAND_OLD_CONTRADICTION in eng_src:
        return "candidate-e0905fd"
    if ENGINE_PR30_OLD_VERIFY in eng_src:
        return "pr30-base"
    return "unknown"


def apply_patch(root: Path, *, with_companion: bool = False) -> str:
    lineage = detect_lineage(root)
    if lineage not in ("pr30-base", "candidate-e0905fd"):
        raise RuntimeError(f"Unsupported or already-patched target lineage: {lineage}")

    http_path = root / "arion/capabilities/http.py"
    http_src = http_path.read_text(encoding="utf-8")
    for old, new, label in [
        (HTTP_OLD_IMPORTS, HTTP_NEW_IMPORTS, "http imports"),
        (HTTP_OLD_TRANSPORT, HTTP_NEW_TRANSPORT, "http StdlibHttpTransport.get"),
        (HTTP_OLD_POST_LOOP, HTTP_NEW_POST_LOOP, "http execute post-loop"),
        (HTTP_OLD_VALIDATE_ANCHOR, HTTP_NEW_VALIDATE_ANCHOR, "http _validate_success_payload"),
    ]:
        if old not in http_src:
            raise RuntimeError(f"Anchor missing in http.py: {label}")
        http_src = http_src.replace(old, new, 1)
    http_path.write_text(http_src, encoding="utf-8")

    eng_path = root / "arion/orchestration/engine.py"
    eng_src = eng_path.read_text(encoding="utf-8")
    if lineage == "pr30-base":
        if ENGINE_PR30_OLD_VERIFY not in eng_src:
            raise RuntimeError("Anchor missing in pr30-base engine.py")
        eng_src = eng_src.replace(ENGINE_PR30_OLD_VERIFY, ENGINE_PR30_NEW_VERIFY, 1)
    else:
        for old, new, label in [
            (ENGINE_CAND_OLD_CONTRADICTION, ENGINE_CAND_NEW_CONTRADICTION, "engine _outcome_contradiction"),
            (ENGINE_CAND_OLD_STAGE_A, ENGINE_CAND_NEW_STAGE_A, "engine _verify Stage A"),
        ]:
            if old not in eng_src:
                raise RuntimeError(f"Anchor missing in candidate engine.py: {label}")
            eng_src = eng_src.replace(old, new, 1)
    eng_path.write_text(eng_src, encoding="utf-8")

    if with_companion:
        if lineage != "candidate-e0905fd":
            raise RuntimeError("--with-companion requires candidate-e0905fd lineage")
        for rel, old, new in [
            ("arion/intelligence/plan_schema.py", PLAN_SCHEMA_CAND_OLD, PLAN_SCHEMA_CAND_NEW),
            ("arion/capabilities/registry.py", REGISTRY_CAND_OLD, REGISTRY_CAND_NEW),
            ("arion/state/outcomes.py", OUTCOMES_CAND_OLD, OUTCOMES_CAND_NEW),
        ]:
            p = root / rel
            s = p.read_text(encoding="utf-8")
            if old not in s:
                raise RuntimeError(f"Companion anchor missing in {rel}")
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
    return lineage


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detect", type=Path, help="Detect target checkout lineage (read-only)")
    parser.add_argument("--apply", type=Path, help="Apply Agent 22 patch to target checkout")
    parser.add_argument(
        "--with-companion",
        action="store_true",
        help="Also apply optional plan_schema/registry/outcomes companion hunks (candidate-e0905fd)",
    )
    args = parser.parse_args()
    if args.detect:
        print(detect_lineage(args.detect.resolve()))
        return 0
    if args.apply:
        lineage = apply_patch(args.apply.resolve(), with_companion=args.with_companion)
        print(f"Applied Agent 22 patch cleanly to {args.apply.resolve()} (lineage={lineage}, companion={args.with_companion})")
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
