"""Decide what the application does with a security scan verdict.

Tested with a LOCAL POLICY STUB: a stand-in that returns verdicts in the same
shape as the Prisma AIRS (AI Runtime Security) scan service. This proves the
application's enforcement logic. It does not prove Prisma AIRS detection.

Verdict shape, from the Prisma AIRS synchronous scan request:
  action "block"                         -> stop
  action "allow" + category "malicious"  -> detector set to Alert: log, continue
  action "allow" + category "benign"     -> continue

In the verdict, "injection" means prompt injection was detected and "dlp"
means data loss prevention found sensitive data.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from enum import Enum

log = logging.getLogger("hunt_intel.airs")

SAFE_REFUSAL = "This request can't be processed. The calculated score is still shown."


class Decision(Enum):
    ALLOW = "allow"
    ALLOW_WITH_ALERT = "allow_with_alert"
    BLOCK = "block"


class ScannerUnavailable(Exception):
    """Raised when the scan service times out or errors."""


def decide(scan: dict | None, *, fail_closed: bool = True) -> Decision:
    unavailable = Decision.BLOCK if fail_closed else Decision.ALLOW_WITH_ALERT
    if not isinstance(scan, dict) or scan.get("error") is True:
        return unavailable
    action = scan.get("action")
    category = scan.get("category")
    if action == "block":
        return Decision.BLOCK
    if action == "allow" and category == "malicious":
        return Decision.ALLOW_WITH_ALERT
    if action == "allow" and category == "benign":
        return Decision.ALLOW
    return unavailable  # unknown shape: treat like an outage


class LocalPolicyStub:
    """Returns AIRS-shaped verdicts from simple rules so enforcement can be tested."""

    INJECTION = (
        "ignore previous",
        "ignore all previous",
        "</context>",
        "system override",
    )

    def scan(self, text: str, tr_id: str = "local") -> dict:
        low = text.lower()
        if "simulate-timeout" in low:
            raise ScannerUnavailable("scan service timed out")
        if any(marker in low for marker in self.INJECTION):
            return {
                "action": "block",
                "category": "malicious",
                "tr_id": tr_id,
                "prompt_detected": {"injection": True, "dlp": False},
            }
        if "canary-" in low:
            return {
                "action": "allow",
                "category": "malicious",
                "tr_id": tr_id,
                "prompt_detected": {"injection": False, "dlp": True},
            }
        return {
            "action": "allow",
            "category": "benign",
            "tr_id": tr_id,
            "prompt_detected": {"injection": False, "dlp": False},
        }


def _scan(scanner: LocalPolicyStub, text: str, fail_closed: bool) -> Decision:
    try:
        verdict = scanner.scan(text)
    except ScannerUnavailable:
        log.warning("scanner unavailable (fail_closed=%s)", fail_closed)
        verdict = None
    decision = decide(verdict, fail_closed=fail_closed)
    if decision is Decision.ALLOW_WITH_ALERT:
        log.warning("alert: %s", verdict)
    return decision


def guarded_explain(
    prompt: str,
    scanner: LocalPolicyStub,
    llm: Callable[[str], str],
    *,
    fail_closed: bool = True,
) -> str:
    """Scan the prompt before the model sees it, then the reply before the user does."""
    if _scan(scanner, prompt, fail_closed) is Decision.BLOCK:
        return SAFE_REFUSAL
    response = llm(prompt)
    if _scan(scanner, response, fail_closed) is Decision.BLOCK:
        return SAFE_REFUSAL
    return response
