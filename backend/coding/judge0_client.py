"""Secure Judge0 sandboxed code execution client (never executes untrusted code in Django)."""

import logging
from typing import Any, Dict, List

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

# Standard Judge0 CE language IDs
JUDGE0_LANGUAGE_IDS: Dict[str, int] = {
    "python": 71,      # Python 3
    "javascript": 63,  # Node.js
    "java": 62,        # OpenJDK
    "cpp": 54,         # C++ (GCC)
}


class SandboxExecutionError(Exception):
    """Raised when the external execution service is unreachable or misconfigured."""


def _map_status(status_id: int, status_desc: str, stdout: str, expected_output: str) -> str:
    if status_id == 3:
        if stdout.strip() == expected_output.strip():
            return "Accepted"
        return "Wrong Answer"
    if status_id == 4:
        return "Wrong Answer"
    if status_id == 5:
        return "Time Limit Exceeded"
    if status_id == 6:
        return "Compilation Error"
    if 7 <= status_id <= 12:
        return "Runtime Error"
    if status_id in (13, 14):
        return "Execution Error"
    return status_desc or "Execution Error"


def execute_against_test_cases(
    *,
    language: str,
    source_code: str,
    test_cases: list,
    time_limit_seconds: float = 2.0,
    memory_limit_kb: int = 262144,
    reveal_hidden: bool = False,
) -> Dict[str, Any]:
    """
    Execute user code remotely via Judge0 against a list of CodingTestCase instances.
    Never uses local eval/exec/subprocess on untrusted user code.
    """
    lang_key = language.lower().strip()
    if lang_key not in JUDGE0_LANGUAGE_IDS:
        raise SandboxExecutionError(f"Unsupported language '{language}'.")

    base_url = (getattr(settings, "JUDGE0_API_URL", "") or "https://ce.judge0.com").rstrip("/")
    api_key = getattr(settings, "JUDGE0_API_KEY", "") or ""
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-Auth-Token"] = api_key
        headers["X-RapidAPI-Key"] = api_key

    language_id = JUDGE0_LANGUAGE_IDS[lang_key]
    results: List[Dict[str, Any]] = []
    passed = 0
    total_points = 0
    earned_points = 0
    max_runtime_ms = 0.0
    max_memory_kb = 0
    overall_verdict = "Accepted"

    for idx, tc in enumerate(test_cases, 1):
        total_points += tc.points
        payload = {
            "language_id": language_id,
            "source_code": source_code,
            "stdin": tc.input_data or "",
            "expected_output": tc.expected_output or "",
            "cpu_time_limit": min(float(time_limit_seconds or 2.0), 10.0),
            "memory_limit": min(int(memory_limit_kb or 262144), 512000),
        }
        try:
            res = requests.post(
                f"{base_url}/submissions",
                params={"base64_encoded": "false", "wait": "true"},
                json=payload,
                headers=headers,
                timeout=20.0,
            )
            if res.status_code >= 500:
                raise SandboxExecutionError(f"Execution sandbox returned HTTP {res.status_code}.")
            if res.status_code == 429:
                raise SandboxExecutionError("Code execution sandbox rate limit reached. Please try again shortly.")
            if res.status_code >= 400:
                raise SandboxExecutionError(f"Code execution request rejected (HTTP {res.status_code}).")
            data = res.json()
        except requests.Timeout:
            raise SandboxExecutionError("Code execution service timed out.")
        except requests.RequestException as exc:
            raise SandboxExecutionError(f"Code execution sandbox unreachable: {str(exc)[:120]}")

        status_obj = data.get("status") or {}
        status_id = int(status_obj.get("id") or 0)
        status_desc = status_obj.get("description") or ""
        stdout = data.get("stdout") or ""
        stderr = data.get("stderr") or ""
        compile_output = data.get("compile_output") or ""
        runtime_ms = round(float(data.get("time") or 0.0) * 1000, 2)
        memory_kb = int(data.get("memory") or 0)

        verdict = _map_status(status_id, status_desc, stdout, tc.expected_output or "")
        max_runtime_ms = max(max_runtime_ms, runtime_ms)
        max_memory_kb = max(max_memory_kb, memory_kb)

        if verdict == "Accepted":
            passed += 1
            earned_points += tc.points
        elif overall_verdict == "Accepted":
            overall_verdict = verdict

        entry: Dict[str, Any] = {
            "case_number": idx,
            "is_sample": tc.is_sample,
            "verdict": verdict,
            "runtime_ms": runtime_ms,
            "memory_kb": memory_kb,
        }
        if tc.is_sample or reveal_hidden:
            entry["input"] = tc.input_data
            entry["expected_output"] = tc.expected_output
            entry["stdout"] = stdout
            entry["stderr"] = stderr or compile_output
        elif verdict in ("Compilation Error", "Runtime Error"):
            entry["stderr"] = (compile_output or stderr)[:500]

        results.append(entry)

        # Stop remaining test cases early on Compilation Error
        if verdict == "Compilation Error":
            overall_verdict = "Compilation Error"
            break

    total_cases = len(test_cases)
    score = round((earned_points / total_points) * 100.0, 2) if total_points else (100.0 if passed == total_cases else 0.0)
    return {
        "verdict": overall_verdict if total_cases else "Accepted",
        "passed_cases": passed,
        "total_cases": total_cases,
        "score": score,
        "runtime_ms": max_runtime_ms,
        "memory_kb": max_memory_kb,
        "results_detail": results,
    }
