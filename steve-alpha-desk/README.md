# Steve Alpha Desk

**An autonomous research briefing desk for a Steve Capital agent, powered by Ace Data Cloud.**

Steve Alpha Desk gives an autonomous capital agent something most agents lack:
a *disciplined, auditable research step* before it is allowed to touch money.

Every cycle it researches the Solana DeFi landscape, synthesises a structured
briefing with explicit risk flags, renders a briefing card, and narrates the
briefing as audio — then hands that to the agent as **context only**.

It never tells the agent to trade.

---

## Why it is built this way

Three design decisions drive everything here.

### 1. The briefing emits observations, never instructions

A research pipeline that outputs "buy X" is a trading bot wearing a lab coat.
This one outputs *observations* and *risk flags*, and says so in its own output.
What executes is decided by the agent's mandate — caps, slippage limits, the
simulation gate, and the owner's signature. Keeping advice out of the briefing
is precisely what makes it safe to run unattended.

This matters on Steve Capital specifically, because Steve is non-custodial:
the agent only ever *prepares* an unsigned transaction. It is simulated before
it is offered, and above the mandate threshold the owner signs it in their own
browser wallet or it does not happen. There is no third path. Research should
respect that boundary rather than try to route around it.

### 2. Billable calls are serialized, on purpose

Ace documents that a trial or un-recharged account may have only **one billable
request in flight at a time** across all keys and services; overlapping calls
return `HTTP 429 too_many_requests`. So every billable call in this project goes
through a single process-wide lock.

Please do not "optimise" this into a thread pool. It will start failing.

Likewise: **on a timeout, never resubmit.** Poll the original `task_id`. A
resubmit burns credits twice for one logical request.

### 3. Evidence is captured as it happens, not reconstructed later

Every API call — billable or not — is appended to a JSONL ledger at the moment
it returns, with the endpoint, HTTP status, duration, and the server's own
`task_id` and `trace_id`.

Non-billable calls (task polling, Ace's `*_list_*` reference tools, which Ace
documents as not consuming credits) are recorded but **excluded from the paid
count**, so the count never overstates itself.

`python run.py report` turns that ledger into a verifiable evidence table.

---

## Pipeline

One cycle makes exactly **five billable Ace requests**:

| # | Service | Call | Purpose |
|---|---------|------|---------|
| 1 | SERP | `google_search` | Solana DeFi yield landscape |
| 2 | SERP | `google_search` | Protocol & ecosystem news |
| 3 | SERP | `google_search` | Security & risk incidents |
| 4 | nano-banana | `generate_image` | Briefing card |
| 5 | Fish Audio | `text_to_speech` | Spoken narration |

Then, locally and for free: parse → risk-flag → synthesise → render Markdown,
JSON, a narration script, and the evidence report.

---

## Quick start

```bash
cd steve-alpha-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # then paste your Ace API key into .env
```

Develop for free first — this touches no network and spends nothing:

```bash
python run.py offline
```

Then validate your key and the endpoint with a single cheap call:

```bash
python run.py probe
```

Then run a full cycle:

```bash
python run.py cycle
python run.py report      # regenerate the evidence table any time
```

---

## Configuration

| Variable | Required | Notes |
|---|---|---|
| `ACEDATACLOUD_API_TOKEN` | yes | From [platform.acedata.cloud/console/applications](https://platform.acedata.cloud/console/applications) → *General application* → API Key. Raw value, no quotes, no `Bearer ` prefix. |
| `ACE_SEARCH_PATH` | no | Override the SERP REST path |
| `ACE_TTS_PATH` | no | Override the Fish TTS REST path |

### A known gap, stated plainly

Ace publishes SERP and Fish Audio as **MCP tools** (`serp_google_search`,
`fish_generate_audio`) and as **SDK methods** (`client.search.google(...)`,
`client.fish.generate(...)`), but does **not** publish their raw REST paths.

The image route (`POST /nano-banana/images`, polled via `/nano-banana/tasks`)
*is* documented and is used verbatim.

So the SERP and TTS paths here are best-effort defaults, overridable from the
environment. `python run.py probe` tells you immediately whether they resolve.
If they do not, you have two good options:

- set `ACE_SEARCH_PATH` / `ACE_TTS_PATH` to the correct routes, or
- drive those two capabilities through Ace's MCP servers instead:
  ```bash
  claude mcp add --transport http --scope user serp https://serp.mcp.acedata.cloud/mcp
  ```

This is flagged rather than hidden, because quietly guessing an endpoint and
reporting success would be worse than saying which part is unverified.

---

## Connecting to Steve Capital

Steve's gateway speaks MCP over streaming HTTP:

```json
{
  "mcpServers": {
    "sap": { "type": "http", "url": "https://mcp.sap.oobeprotocol.ai/mcp" }
  }
}
```

The SAP gateway exposes 390+ tools across Jupiter, Meteora, Kamino, Pump.fun and
others, and holds no keys. Ace's servers mount alongside it:

```json
{
  "mcpServers": {
    "sap":  { "type": "http", "url": "https://mcp.sap.oobeprotocol.ai/mcp" },
    "serp": { "type": "http", "url": "https://serp.mcp.acedata.cloud/mcp" },
    "fish": { "type": "http", "url": "https://fish.mcp.acedata.cloud/mcp" }
  }
}
```

The briefing this project writes is what you hand the agent as context. The
agent reads it, weighs it against its mandate, and — if anything at all is
warranted — builds an unsigned transaction for you to review and sign.

---

## Output

```
out/
  briefing-<ts>.md       human-readable briefing
  briefing-<ts>.json     structured form (agent-readable)
  narration-<ts>.txt     TTS script (markdown-scrubbed)
  image-<ts>.json        image task result
  tts-<ts>.json          TTS task result
evidence/
  ace_ledger.jsonl       append-only record of every call
  ACE_EVIDENCE.md        generated evidence table
```

---

## Safety notes

- This software performs **no trading and holds no keys.** It calls a search
  API, an image API and a TTS API, and writes files.
- Funding an agent is an explicit transfer that you sign. Signing in does not
  deposit anything.
- Nothing here constitutes financial advice, and no agent automation implies
  protection from loss.

## License

MIT
