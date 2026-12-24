"""
Briefing synthesis.

This module deliberately contains NO network calls and NO trading logic. It
turns raw SERP results into a structured, auditable briefing that a Steve
Capital agent can read as decision context.

Design rule that matters for this project: the briefing never emits an
instruction like "buy X". It emits *observations* and *risk flags*. The agent's
mandate -- caps, slippage limits, simulation gate, owner signature -- is what
decides whether anything executes. Keeping advice out of the briefing is what
makes the whole pipeline safe to run autonomously.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


# Terms that should raise a risk flag if they show up in retrieved headlines.
RISK_TERMS = (
    "exploit", "hack", "drained", "rug", "depeg", "insolvency", "halt",
    "paused", "vulnerability", "postmortem", "incident", "attack",
    "liquidation cascade", "oracle failure",
)


@dataclass
class Observation:
    topic: str
    headline: str
    source: str
    url: str
    snippet: str = ""


@dataclass
class Briefing:
    generated_utc: str
    topics: list[str]
    observations: list[Observation] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    # -- renderers ---------------------------------------------------------
    def to_markdown(self) -> str:
        lines = [
            "# Steve Alpha Desk — Daily Briefing",
            "",
            f"Generated: `{self.generated_utc}`",
            f"Topics queried: {', '.join(f'`{t}`' for t in self.topics)}",
            "",
        ]

        if self.risk_flags:
            lines += ["## ⚠️ Risk flags", ""]
            lines += [f"- {f}" for f in self.risk_flags]
            lines += [""]
        else:
            lines += ["## Risk flags", "", "- None detected in this cycle.", ""]

        lines += ["## Observations", ""]
        if not self.observations:
            lines += ["- No results retrieved.", ""]
        else:
            by_topic: dict[str, list[Observation]] = {}
            for o in self.observations:
                by_topic.setdefault(o.topic, []).append(o)
            for topic, obs in by_topic.items():
                lines += [f"### {topic}", ""]
                for o in obs:
                    lines.append(f"- **{o.headline}** — {o.source}")
                    if o.snippet:
                        lines.append(f"  > {o.snippet}")
                    if o.url:
                        lines.append(f"  <{o.url}>")
                lines.append("")

        lines += [
            "## How this is used",
            "",
            "This briefing is *context only*. It contains no trade instruction.",
            "The agent evaluates it against its configured mandate; any on-chain",
            "action is built unsigned, passed through the simulation gate, and",
            "requires the owner's signature above the mandate threshold.",
            "",
        ]
        if self.notes:
            lines += ["## Notes", ""] + [f"- {n}" for n in self.notes] + [""]
        return "\n".join(lines)

    def to_narration(self, *, max_chars: int = 2800) -> str:
        """
        A spoken-word script for TTS. Kept short because voice models are
        charged per character -- padding this is paying for silence.

        The text is scrubbed of markdown: a TTS model will happily read
        backticks, asterisks and angle brackets out loud, which ruins the
        audio and still bills you for the characters.
        """
        topic_word = "topic" if len(self.topics) == 1 else "topics"
        obs_word = "observation" if len(self.observations) == 1 else "observations"
        parts = [
            "Steve Alpha Desk briefing.",
            f"{len(self.observations)} {obs_word} across "
            f"{len(self.topics)} {topic_word}.",
        ]

        if self.risk_flags:
            n = len(self.risk_flags)
            flag_word = "risk flag" if n == 1 else "risk flags"
            parts.append(f"{n} {flag_word} raised.")
            for term, headline in self._risk_pairs()[:3]:
                parts.append(f"Term {term}, in: {_speakable(headline)}.")
        else:
            parts.append("No risk flags this cycle.")

        for o in self.observations[:6]:
            parts.append(f"{_speakable(o.topic)}: {_speakable(o.headline)}.")

        parts.append(
            "This briefing is context only and contains no trade instruction. "
            "Any on-chain action requires the owner's signature."
        )
        return _speakable(" ".join(parts))[:max_chars]

    def _risk_pairs(self) -> list[tuple[str, str]]:
        """Recover (term, headline) from the stored flag strings."""
        pairs: list[tuple[str, str]] = []
        for f in self.risk_flags:
            m = re.match(r"`(?P<term>[^`]+)`\s+seen in:\s*(?P<head>.*)", f)
            if m:
                pairs.append((m.group("term"), m.group("head")))
            else:
                pairs.append(("flag", f))
        return pairs

    def to_image_prompt(self) -> str:
        """Prompt for the briefing card image."""
        risk = "with a visible risk-alert band" if self.risk_flags else "calm, no alerts"
        return (
            "A clean, modern financial dashboard card titled 'Steve Alpha Desk', "
            "dark background, teal and amber accents, minimal flat vector style, "
            f"showing {len(self.observations)} compact data rows and a small "
            f"Solana-style geometric motif, {risk}. "
            "No text labels, no words, no lettering. Crisp, high contrast, 16:9."
        )


_MD_NOISE = re.compile(r"[`*_<>#\[\]|]+")
_WS = re.compile(r"\s+")


def _speakable(text: str) -> str:
    """Strip markdown/symbol noise so a TTS model does not read it aloud."""
    cleaned = _MD_NOISE.sub(" ", text)
    cleaned = cleaned.replace("&amp;", " and ").replace("&", " and ")
    cleaned = _WS.sub(" ", cleaned).strip()
    return _WS.sub(" ", cleaned.replace(" .", ".").replace(" ,", ","))


def _iter_results(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Pull result rows out of a SERP response without assuming one exact shape.

    Ace does not publish the SERP response schema, so this probes the common
    container keys rather than hard-coding one and crashing on a mismatch.
    """
    if not isinstance(payload, dict):
        return []
    for key in ("organic", "organic_results", "results", "items", "data"):
        val = payload.get(key)
        if isinstance(val, list) and val and isinstance(val[0], dict):
            return val
        if isinstance(val, dict):
            for inner in ("organic", "organic_results", "results", "items"):
                v2 = val.get(inner)
                if isinstance(v2, list) and v2 and isinstance(v2[0], dict):
                    return v2
    return []


def _field(row: dict[str, Any], *names: str, default: str = "") -> str:
    for n in names:
        v = row.get(n)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return default


def build_briefing(
    raw: list[tuple[str, dict[str, Any]]],
    *,
    per_topic: int = 4,
) -> Briefing:
    """
    `raw` is a list of (topic, serp_response) pairs, in the order queried.
    """
    brief = Briefing(
        generated_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        topics=[t for t, _ in raw],
    )

    for topic, payload in raw:
        rows = _iter_results(payload)
        if not rows:
            brief.notes.append(
                f"No parseable results for `{topic}` — the SERP response shape "
                f"may differ from what this parser probes. Keys seen: "
                f"{sorted(payload.keys())[:10] if isinstance(payload, dict) else type(payload)}"
            )
            continue

        for row in rows[:per_topic]:
            headline = _field(row, "title", "headline", "name")
            if not headline:
                continue
            obs = Observation(
                topic=topic,
                headline=headline,
                source=_field(row, "source", "displayed_link", "domain",
                              default="unknown"),
                url=_field(row, "link", "url", "href"),
                snippet=_field(row, "snippet", "description", "summary")[:280],
            )
            brief.observations.append(obs)

            haystack = f"{obs.headline} {obs.snippet}".lower()
            for term in RISK_TERMS:
                if re.search(rf"\b{re.escape(term)}\b", haystack):
                    flag = f"`{term}` seen in: {obs.headline[:90]}"
                    if flag not in brief.risk_flags:
                        brief.risk_flags.append(flag)

    return brief
