"""
The Steve Alpha Desk pipeline.

Five BILLABLE Ace requests per cycle, run strictly in sequence:

    1. SERP  — Solana DeFi yield landscape
    2. SERP  — protocol / ecosystem news
    3. SERP  — security & risk incidents
    4. Image — briefing card (nano-banana)
    5. TTS   — spoken narration (Fish Audio)

Five is not an accident: it is the minimum the Ace side-track requires
("at least five successful paid service requests"). Each cycle therefore
satisfies the requirement on its own, and a second cycle gives you margin in
case one call is later disputed.

Everything is serialized because trial/un-recharged Ace accounts allow only one
billable request in flight at a time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .ace import AceClient, AceError
from .brief import Briefing, build_briefing


DEFAULT_TOPICS: list[tuple[str, str]] = [
    ("Solana DeFi yields",
     "Solana DeFi lending yields Kamino Orca Meteora APY this week"),
    ("Protocol & ecosystem news",
     "Solana DeFi protocol launch upgrade announcement this week"),
    ("Security & risk",
     "Solana DeFi exploit vulnerability incident postmortem this week"),
]


@dataclass
class CycleResult:
    started_utc: str
    finished_utc: str
    briefing_md_path: Path | None
    narration_path: Path | None
    image_task_id: str | None
    tts_task_id: str | None
    billable_calls: int
    briefing: Briefing | None
    errors: list[str]


def run_cycle(
    client: AceClient,
    *,
    out_dir: Path,
    topics: list[tuple[str, str]] | None = None,
    make_image: bool = True,
    make_audio: bool = True,
    country: str = "us",
    time_range: str | None = "qdr:w",   # last week
) -> CycleResult:
    topics = topics or DEFAULT_TOPICS
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    errors: list[str] = []
    billable = 0

    # --- 1..3: research (billable SERP calls, strictly sequential) --------
    raw: list[tuple[str, dict[str, Any]]] = []
    for label, query in topics:
        try:
            resp = client.google_search(
                query, country=country, time_range=time_range
            )
            billable += 1
            raw.append((label, resp))
            print(f"  [serp] ok   {label}")
        except AceError as exc:
            errors.append(f"SERP '{label}': {exc}")
            print(f"  [serp] FAIL {label}: {exc}")

    briefing = build_briefing(raw) if raw else None

    briefing_path: Path | None = None
    if briefing:
        briefing_path = out_dir / f"briefing-{stamp}.md"
        briefing_path.write_text(briefing.to_markdown(), encoding="utf-8")
        (out_dir / f"briefing-{stamp}.json").write_text(
            json.dumps(
                {
                    "generated_utc": briefing.generated_utc,
                    "topics": briefing.topics,
                    "risk_flags": briefing.risk_flags,
                    "observations": [
                        {
                            "topic": o.topic,
                            "headline": o.headline,
                            "source": o.source,
                            "url": o.url,
                            "snippet": o.snippet,
                        }
                        for o in briefing.observations
                    ],
                    "notes": briefing.notes,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"  [brief] wrote {briefing_path.name} "
              f"({len(briefing.observations)} obs, "
              f"{len(briefing.risk_flags)} risk flags)")

    # --- 4: briefing card image (billable) --------------------------------
    image_task_id: str | None = None
    if make_image and briefing:
        try:
            resp = client.generate_image(
                briefing.to_image_prompt(), count=1, aspect_ratio="16:9"
            )
            billable += 1
            image_task_id = resp.get("task_id")
            print(f"  [image] submitted task {image_task_id}")
            if image_task_id:
                try:
                    done = client.wait_for_task(image_task_id)
                    (out_dir / f"image-{stamp}.json").write_text(
                        json.dumps(done, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    print("  [image] completed")
                except AceError as exc:
                    errors.append(f"image poll: {exc}")
                    print(f"  [image] poll issue: {exc}")
        except AceError as exc:
            errors.append(f"image: {exc}")
            print(f"  [image] FAIL {exc}")

    # --- 5: narration (billable) ------------------------------------------
    narration_path: Path | None = None
    tts_task_id: str | None = None
    if make_audio and briefing:
        script = briefing.to_narration()
        narration_path = out_dir / f"narration-{stamp}.txt"
        narration_path.write_text(script, encoding="utf-8")
        try:
            resp = client.text_to_speech(script)
            billable += 1
            tts_task_id = resp.get("task_id")
            (out_dir / f"tts-{stamp}.json").write_text(
                json.dumps(resp, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"  [tts] submitted ({len(script)} chars) task {tts_task_id}")
        except AceError as exc:
            errors.append(f"tts: {exc}")
            print(f"  [tts] FAIL {exc}")

    finished = datetime.now(timezone.utc)
    return CycleResult(
        started_utc=started.isoformat(timespec="seconds"),
        finished_utc=finished.isoformat(timespec="seconds"),
        briefing_md_path=briefing_path,
        narration_path=narration_path,
        image_task_id=image_task_id,
        tts_task_id=tts_task_id,
        billable_calls=billable,
        briefing=briefing,
        errors=errors,
    )


def render_evidence_report(client: AceClient) -> str:
    """
    Build the human-readable evidence table for the Superteam submission.

    This is the artifact you paste (or attach) as proof of the five paid
    requests. It is generated from the append-only ledger, not retyped.
    """
    paid = client.ledger.paid_successful()
    allc = client.ledger.entries()

    lines = [
        "# Ace Data Cloud — paid request evidence",
        "",
        f"Generated: `{datetime.now(timezone.utc).isoformat(timespec='seconds')}`",
        f"Ledger: `{client.ledger.path}`",
        "",
        f"**Successful billable requests: {len(paid)}** "
        f"(total recorded calls incl. non-billable polls: {len(allc)})",
        "",
        "Non-billable calls (task polling, reference/list tools) are recorded "
        "but excluded from the count, because Ace documents those as not "
        "consuming credits.",
        "",
        "| # | UTC | Service | Operation | HTTP | ms | task_id | trace_id |",
        "|---|-----|---------|-----------|-----:|---:|---------|----------|",
    ]
    for i, e in enumerate(paid, 1):
        lines.append(
            "| {n} | {utc} | {svc} | {op} | {code} | {ms} | `{task}` | `{trace}` |".format(
                n=i,
                utc=e.get("utc", ""),
                svc=e.get("service", ""),
                op=e.get("operation", ""),
                code=e.get("http_status", ""),
                ms=e.get("duration_ms", ""),
                task=e.get("task_id") or "—",
                trace=e.get("trace_id") or "—",
            )
        )

    lines += [
        "",
        "## Verification",
        "",
        "- Each row was written at the moment the call returned, to an "
        "append-only JSONL ledger.",
        "- `task_id` / `trace_id` are the server's own identifiers and can be "
        "cross-checked against the Ace console's request history.",
        "- Cross-check the account's credit balance before and after the run: "
        "a drop confirms these were paid (not trial-funded) requests.",
        "",
    ]
    if len(paid) < 5:
        lines += [
            f"> ⚠️ Only {len(paid)} successful billable requests so far. The "
            "Ace side-track requires **at least 5**. Run another cycle.",
            "",
        ]
    return "\n".join(lines)
