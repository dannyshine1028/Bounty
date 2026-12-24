"""
Ace Data Cloud client with a built-in evidence ledger.

Why the ledger matters here: the bounty requires proof of "at least five
successful PAID service requests using purchased Ace credits". Screenshotting a
console after the fact is fragile and easy to dispute. So every billable call
this client makes is recorded at the moment it happens -- endpoint, task id,
trace id, HTTP status, timing and the server's own response metadata -- into an
append-only JSONL ledger that doubles as the submission artifact.

Operational constraint that drove the design (from Ace's own docs):
  Trial / un-recharged accounts may run only ONE billable request at a time
  across all keys and services. Overlapping requests return HTTP 429
  `too_many_requests`. Therefore every billable call in this project is
  SERIALIZED behind a single lock. Do not "optimise" this into a thread pool.

Also: on a timeout, do NOT resubmit. Poll the original task_id. A resubmit
burns credits twice and can double-charge for one logical request.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

# --- Verified from Ace Data Cloud docs / repos -------------------------------
# Base URL and auth scheme are confirmed:
#   Authorization: Bearer <ACEDATACLOUD_API_TOKEN>
DEFAULT_BASE_URL = "https://api.acedata.cloud"

# Confirmed REST route (documented with a verbatim curl example):
#   POST /nano-banana/images   -> returns task_id
#   POST /nano-banana/tasks    -> poll by task_id
IMAGE_GENERATE_PATH = "/nano-banana/images"
IMAGE_TASKS_PATH = "/nano-banana/tasks"

# NOT confirmed in public docs. Ace publishes the SERP and Fish capabilities as
# MCP tools (`serp_google_search`, `fish_generate_audio`) and as SDK methods
# (`client.search.google(...)`, `client.fish.generate(...)`), but the raw REST
# paths are not published. These are best-effort defaults and are overridable
# from the environment so the first run can correct them without a code edit.
#
#   ACE_SEARCH_PATH=/serp/google   (for example)
#   ACE_TTS_PATH=/fish/audios      (for example)
#
# `run.py --probe` will try the SDK first and fall back to these.
SEARCH_PATH = os.getenv("ACE_SEARCH_PATH", "/serp/google")
TTS_PATH = os.getenv("ACE_TTS_PATH", "/fish/audios")

# Reference/list tools on Ace are explicitly documented as NOT consuming
# credits. They therefore must never be counted toward the "5 paid requests".
NON_BILLABLE_HINTS = ("list_", "/list", "usage_guide", "/models")


class AceError(RuntimeError):
    """Raised for a non-retryable Ace API failure."""


class InsufficientBalance(AceError):
    """HTTP 402 -- the account has no paid credit left."""


class TooManyRequests(AceError):
    """HTTP 429 -- a billable request is already in flight (trial accounts)."""


@dataclass
class LedgerEntry:
    """One recorded API call. This is the bounty's proof artifact."""

    seq: int
    local_id: str
    utc: str
    service: str          # "serp" | "nano-banana" | "fish"
    operation: str        # human-readable, e.g. "google_search"
    billable: bool
    method: str
    url: str
    http_status: int | None
    ok: bool
    duration_ms: int
    task_id: str | None = None
    trace_id: str | None = None
    request_summary: dict[str, Any] = field(default_factory=dict)
    response_summary: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class EvidenceLedger:
    """Append-only JSONL ledger of every API call, written as it happens."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._seq = self._resume_seq()

    def _resume_seq(self) -> int:
        if not self.path.exists():
            return 0
        n = 0
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    n += 1
        return n

    def record(self, entry: LedgerEntry) -> None:
        with self._lock:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")

    def next_seq(self) -> int:
        with self._lock:
            self._seq += 1
            return self._seq

    # -- reporting ---------------------------------------------------------
    def entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        out = []
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    out.append(json.loads(line))
        return out

    def paid_successful(self) -> list[dict[str, Any]]:
        """The requests that actually count toward the bounty's '5 paid'."""
        return [e for e in self.entries() if e.get("billable") and e.get("ok")]


class AceClient:
    """
    Thin, honest wrapper over Ace Data Cloud.

    Every billable call goes through `_billable_call`, which:
      1. takes the global serialization lock (trial-account 429 avoidance),
      2. times the call,
      3. records it to the evidence ledger whether it succeeds or fails.
    """

    # One lock for the whole process: Ace limits concurrency per ACCOUNT, not
    # per client instance, so the lock must be class-level.
    _billing_lock = threading.Lock()

    def __init__(
        self,
        token: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        ledger: EvidenceLedger | None = None,
        timeout: float = 120.0,
    ):
        self.token = token or os.getenv("ACEDATACLOUD_API_TOKEN", "").strip()
        if not self.token:
            raise AceError(
                "ACEDATACLOUD_API_TOKEN is not set. Get a key at "
                "https://platform.acedata.cloud/console/applications "
                "(General application -> API Key). Paste the raw value with no "
                "quotes and no 'Bearer ' prefix."
            )
        if self.token.lower().startswith("bearer "):
            raise AceError(
                "ACEDATACLOUD_API_TOKEN must not include the 'Bearer ' prefix."
            )
        if self.token.startswith("platform-"):
            raise AceError(
                "That looks like an account-management 'platform-...' token. "
                "It cannot be used for generation calls. Create a General "
                "application key instead."
            )
        self.base_url = base_url.rstrip("/")
        self.ledger = ledger or EvidenceLedger(Path("evidence/ace_ledger.jsonl"))
        self._client = httpx.Client(
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "AceClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- core --------------------------------------------------------------
    def _billable_call(
        self,
        *,
        service: str,
        operation: str,
        path: str,
        payload: dict[str, Any],
        billable: bool = True,
        request_summary: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        local_id = uuid.uuid4().hex[:12]

        lock = self._billing_lock if billable else _NullLock()
        with lock:
            started = time.perf_counter()
            status: int | None = None
            body: dict[str, Any] = {}
            err: str | None = None
            ok = False
            try:
                resp = self._client.post(url, json=payload)
                status = resp.status_code
                try:
                    body = resp.json()
                except Exception:
                    body = {"_raw": resp.text[:500]}

                if status == 402:
                    raise InsufficientBalance(
                        "Ace returned 402: insufficient balance for a paid "
                        "operation. Top up at platform.acedata.cloud before "
                        "continuing -- trial credits do not satisfy this "
                        "bounty's 'paid request' requirement."
                    )
                if status == 429:
                    raise TooManyRequests(
                        "Ace returned 429 too_many_requests. On a trial/"
                        "un-recharged account only ONE billable request may be "
                        "in flight at a time. Calls are already serialized "
                        "here, so this usually means another process or an "
                        "earlier task is still running. Wait and retry."
                    )
                if status >= 400:
                    raise AceError(f"Ace {status} on {path}: {str(body)[:300]}")

                ok = bool(body.get("success", True))
            except Exception as exc:  # recorded, then re-raised
                err = f"{type(exc).__name__}: {exc}"
                raise
            finally:
                duration_ms = int((time.perf_counter() - started) * 1000)
                self.ledger.record(
                    LedgerEntry(
                        seq=self.ledger.next_seq(),
                        local_id=local_id,
                        utc=datetime.now(timezone.utc).isoformat(),
                        service=service,
                        operation=operation,
                        billable=billable,
                        method="POST",
                        url=url,
                        http_status=status,
                        ok=ok,
                        duration_ms=duration_ms,
                        task_id=body.get("task_id"),
                        trace_id=body.get("trace_id"),
                        request_summary=request_summary or _summarize(payload),
                        response_summary=_summarize(body),
                        error=err,
                    )
                )
        return body

    # -- capabilities ------------------------------------------------------
    def google_search(
        self, query: str, *, country: str = "us", time_range: str | None = None
    ) -> dict[str, Any]:
        """
        One billable Google SERP query.

        NOTE: the REST path for SERP is not published by Ace. If this 404s,
        set ACE_SEARCH_PATH, or switch this project to the MCP tool
        `serp_google_search` / SDK `client.search.google(query=...)`.
        """
        payload: dict[str, Any] = {"query": query, "country": country}
        if time_range:
            payload["time_range"] = time_range
        return self._billable_call(
            service="serp",
            operation="google_search",
            path=SEARCH_PATH,
            payload=payload,
            request_summary={"query": query, "country": country,
                             "time_range": time_range},
        )

    def generate_image(
        self,
        prompt: str,
        *,
        model: str = "nano-banana-pro",
        count: int = 1,
        aspect_ratio: str | None = None,
    ) -> dict[str, Any]:
        """One billable image generation (verified REST route)."""
        payload: dict[str, Any] = {
            "action": "generate",
            "model": model,
            "prompt": prompt,
            "count": count,
        }
        if aspect_ratio:
            payload["aspect_ratio"] = aspect_ratio
        return self._billable_call(
            service="nano-banana",
            operation="generate_image",
            path=IMAGE_GENERATE_PATH,
            payload=payload,
            request_summary={"model": model, "count": count,
                             "prompt_chars": len(prompt)},
        )

    def poll_image_task(self, task_id: str) -> dict[str, Any]:
        """
        Poll an image task. Polling is NOT a new billable generation, so it is
        recorded as non-billable and never counts toward the paid-request total.
        """
        return self._billable_call(
            service="nano-banana",
            operation="poll_task",
            path=IMAGE_TASKS_PATH,
            payload={"action": "retrieve", "id": task_id},
            billable=False,
            request_summary={"task_id": task_id},
        )

    def text_to_speech(
        self, text: str, *, model: str = "s2.1-pro"
    ) -> dict[str, Any]:
        """
        One billable TTS request (Fish Audio).

        NOTE: the REST path for Fish is not published. If this 404s, set
        ACE_TTS_PATH, or use the MCP tool `fish_generate_audio` / SDK
        `client.fish.generate(text=...)`.
        """
        return self._billable_call(
            service="fish",
            operation="text_to_speech",
            path=TTS_PATH,
            payload={"text": text, "model": model},
            request_summary={"model": model, "text_chars": len(text)},
        )

    def wait_for_task(
        self,
        task_id: str,
        *,
        poll_seconds: float = 5.0,
        max_wait_seconds: float = 600.0,
    ) -> dict[str, Any]:
        """
        Poll a task to completion.

        Critically: this never resubmits the original request. Ace's docs are
        explicit that a timeout must be resolved by querying the task id, not
        by sending the job again.
        """
        deadline = time.monotonic() + max_wait_seconds
        last: dict[str, Any] = {}
        while time.monotonic() < deadline:
            last = self.poll_image_task(task_id)
            data = last.get("data") or {}
            state = str(
                last.get("state") or last.get("status") or
                (data.get("state") if isinstance(data, dict) else "") or ""
            ).lower()
            if state in {"success", "succeeded", "completed", "done"}:
                return last
            if state in {"failed", "error"}:
                raise AceError(f"Task {task_id} failed: {str(last)[:300]}")
            if data and state == "":
                # Some routes return the finished payload with no state field.
                return last
            time.sleep(poll_seconds)
        raise AceError(
            f"Task {task_id} did not finish within {max_wait_seconds}s. "
            f"Do NOT resubmit -- poll this task id again. Last: {str(last)[:200]}"
        )


class _NullLock:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *exc: object) -> None:
        return None


def _summarize(obj: Any, *, limit: int = 600) -> dict[str, Any]:
    """Keep the ledger readable: never dump whole base64 blobs or SERP bodies."""
    if not isinstance(obj, dict):
        return {"_value": str(obj)[:limit]}
    out: dict[str, Any] = {}
    for k, v in obj.items():
        if isinstance(v, str):
            out[k] = v[:limit] + ("…" if len(v) > limit else "")
        elif isinstance(v, (int, float, bool)) or v is None:
            out[k] = v
        elif isinstance(v, list):
            out[k] = f"[{len(v)} items]"
        elif isinstance(v, dict):
            out[k] = {kk: (str(vv)[:120]) for kk, vv in list(v.items())[:8]}
        else:
            out[k] = str(type(v))
    return out
