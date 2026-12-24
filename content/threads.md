# 技術スレッド原稿 × 6

> **XP根拠**: Technical thread = 250–1,000+ XP、ブースト **2.0x** → 最大2,000+ XP/本
> Video content 1.75x / Integration content 1.5x も該当すれば重畳
>
> **投稿ルール**: 全投稿で `@OOBEonSol` `@SteveCapitalOS` をタグ。
> パートナー言及回では `@Multihopper` / `@acedatacloud` も追加。
>
> **質が全て**: ミッションは「verified」判定。中身の薄い連投は逆効果。
> 1本ずつ、実際に手を動かした内容だけを書く。

---

## Thread 1 — 非カストディアル・エージェントの設計（最初に投下する基礎回）

**狙い**: 技術的信頼を最初に確立する。Steveの設計思想を正確に説明できる人は少ない。

```
1/
Most "autonomous trading agents" quietly ask you to hand over a key.

Steve Capital doesn't. I spent a day reading how its signing path actually
works, and the design is stricter than I expected.

Here's the architecture 🧵
@OOBEonSol @SteveCapitalOS
```

```
2/
First thing that matters: there are TWO wallets, not one.

• owner wallet — authenticates you (SIWS), and funds things
• agent wallet — created by Steve, where the agent operates

They are deliberately separate. The agent never touches the owner wallet.
```

```
3/
The agent cannot sign. At all.

From the docs, the things the agent can never do:
 — Sign transactions. There is no agent-side key.
 — Move funds without your signature above your configured threshold.
 — Touch other wallets.

"There is no agent-side key" is doing a lot of work in that sentence.
```

```
4/
So what DOES the agent do? It prepares.

The flow:
 1. agent decides an action is needed
 2. the tool call returns an *unsigned* transaction built by the gateway
 3. Steve renders a Transaction Preview
 4. you sign in your browser wallet — or you reject

"There is no third path."
```

```
5/
Step 3 is the part people skip past.

The preview covers every instruction, every amount, the fee payer, and the
risk class. Not a summary — the actual instruction set.

An agent that can only propose a fully-previewed transaction is a very
different threat model from one holding a hot key.
```

```
6/
There's also a simulation gate before any of that.

The transaction is constructed and simulated without signing and without
broadcasting. If the simulation fails, the action is blocked.

So a malformed or doomed tx dies before it ever reaches your wallet prompt.
```

```
7/
The threshold is the interesting knob.

Actions below a configurable threshold run with less friction. Above it,
an explicit signature is ALWAYS required.

And critically: "The threshold is part of your mandate, not a global
constant." You own where that line sits.
```

```
8/
One more detail I liked: signing in grants nothing financial.

SIWS authenticates identity — "the signature grants no spending rights."
Sessions expire. Financial actions re-verify wallet state.

Funding a vault is a separate, explicit transfer. Logging in deposits nothing.
```

```
9/
Why I think this matters beyond Steve:

the industry keeps shipping "autonomous" agents whose autonomy is really just
"we hold your key and promise to behave."

Propose-simulate-preview-sign is a better default. It survives a compromised
agent.

Next thread: what I built on top of it.
@OOBEonSol @SteveCapitalOS
```

---

## Thread 2 — Steve Alpha Desk のアーキテクチャ（自作プロジェクト公開回）

**狙い**: Integration content ブースト(1.5x)も狙える。Ace/MultiHopper提出の土台。

```
1/
I built a research desk for my Steve Capital agent.

It researches Solana DeFi, flags risk, renders a briefing card, narrates it
as audio — and then refuses to tell the agent what to trade.

That last part is the whole design. 🧵
@OOBEonSol @SteveCapitalOS @acedatacloud
```

```
2/
The problem I wanted to fix:

an agent with tool access and no research discipline will happily act on the
first thing it reads. The failure isn't bad tools — it's that nothing sits
between "retrieved a headline" and "built a transaction."

So I built that layer.
```

```
3/
Steve Alpha Desk, one cycle:

 1. SERP → Solana DeFi yield landscape
 2. SERP → protocol & ecosystem news
 3. SERP → security & risk incidents
 4. image → briefing card
 5. TTS  → spoken narration

Then locally: parse → risk-flag → synthesise. Free, no network.
```

```
4/
The output is deliberately boring.

It emits *observations* and *risk flags*. Never "buy X."

A research pipeline that outputs a trade instruction is a trading bot wearing
a lab coat. What executes is decided by the agent's mandate and your
signature — not by a headline.
```

```
5/
Risk flagging is dumb on purpose — and that's a feature.

It scans retrieved text for a fixed vocabulary: exploit, drained, depeg,
oracle failure, postmortem, halt, liquidation cascade…

Deterministic, auditable, no model in the loop deciding what counts as scary.
```

```
6/
MCP composition is what makes this click.

Steve's gateway and Ace's services mount side by side:

{"mcpServers":{
  "sap":  {"type":"http","url":"https://mcp.sap.oobeprotocol.ai/mcp"},
  "serp": {"type":"http","url":"https://serp.mcp.acedata.cloud/mcp"},
  "fish": {"type":"http","url":"https://fish.mcp.acedata.cloud/mcp"}
}}
```

```
7/
SAP alone exposes 390+ tools — Jupiter, Meteora, Kamino, Pump.fun and more —
and the gateway holds no keys.

So the agent gets reach without custody. The research layer gets reach
without execution rights. Those are separable concerns and should stay that way.
```

```
8/
The briefing lands as context. The agent reads it, weighs it against its
mandate, and if anything is warranted at all, builds an unsigned transaction
for me to review.

Research informs. Mandate constrains. Signature decides.

Code + writeup below 👇
@OOBEonSol @SteveCapitalOS
```

---

## Thread 3 — 従量課金APIの運用規律（実運用で刺さる回）

**狙い**: 実際にハマった罠を書く＝信頼性が高い。他の参加者が必ず踏む。

```
1/
If you're wiring a metered API into an autonomous agent, two defaults will
cost you real money.

I hit both this week building on @acedatacloud inside Steve Capital.

Neither is obvious from the happy path. 🧵
@OOBEonSol @SteveCapitalOS
```

```
2/
Trap 1: concurrency.

A trial / un-recharged account may have only ONE billable request in flight
at a time — across all keys and all services.

Overlap them and you get HTTP 429 too_many_requests.
```

```
3/
The instinct when you see "5 API calls" is a thread pool. Don't.

I put every billable call behind a single process-wide lock. The lock is
class-level, not per-instance, because the limit is per ACCOUNT.

A per-client lock would still 429 the moment you make a second client.
```

```
4/
Trap 2: timeouts.

The reflex is to resubmit. That is exactly wrong on a task-based API.

A resubmit creates a SECOND billable job for one logical request. You pay
twice and still only want one result.

Correct move: poll the original task_id. Never resend.
```

```
5/
So `wait_for_task` in my client has no retry-the-request path at all.

It polls, it times out, and its error message says, in as many words:
"Do NOT resubmit — poll this task id again."

Make the wrong thing hard to do by accident.
```

```
6/
Bonus trap: not every call is billable.

Ace documents its reference/list tools (serp_list_countries, *_list_models…)
as NOT consuming credits.

If you count those as usage, your "5 paid requests" is a fiction. I record
them, then explicitly exclude them from the count.
```

```
7/
Which leads to the thing I'd actually recommend copying:

log evidence at call time, not after.

Every call appends to a JSONL ledger the moment it returns — endpoint, HTTP
status, duration, and the server's own task_id and trace_id.
```

```
8/
Reconstructing usage later from a console screenshot is fragile and
disputable. A ledger written synchronously with the call is neither.

It also means my proof-of-usage report is *generated*, never retyped.

Metered APIs + autonomous agents = you want receipts.
@OOBEonSol @SteveCapitalOS @acedatacloud
```

---

## Thread 4 — MCP合成の実践（Integration content 1.5x狙い）

```
1/
MCP's real superpower isn't any single server. It's that you can mount
several and let one agent compose across them.

Concretely: Solana execution + web research + voice, in one agent.

Here's the setup and what breaks. 🧵
@OOBEonSol @SteveCapitalOS
```

```
2/
The mount. Three servers, one config:

 sap  → https://mcp.sap.oobeprotocol.ai/mcp   (390+ Solana tools)
 serp → https://serp.mcp.acedata.cloud/mcp    (Google search)
 fish → https://fish.mcp.acedata.cloud/mcp    (TTS)

All streaming HTTP. No SDK lock-in.
```

```
3/
For Claude Code it's one command per server:

  claude mcp add --transport http --scope user \
    serp https://serp.mcp.acedata.cloud/mcp

Hosted servers can do browser OAuth, so no key ends up pasted in a config
file. That's a meaningful security win over env-var sprawl.
```

```
4/
Local stdio is the alternative. Ace ships each server to PyPI:

  uvx mcp-serp
  uvx mcp-nanobanana-pro
  uvx mcp-fish

with ACEDATACLOUD_API_TOKEN in env. Useful when you want the call to
originate from your own machine.
```

```
5/
What actually breaks: tool-name collisions and scope confusion.

Namespaced names save you — serp_google_search, fish_generate_audio,
nanobanana_generate_image. Boring, explicit, no ambiguity about which
server owns a verb.
```

```
6/
The subtler issue is *authority*, not naming.

sap can move money. serp cannot. An agent that treats every mounted tool as
equally trusted has flattened a security boundary that the servers were
careful to keep.

Compose capabilities. Don't compose trust.
```

```
7/
My rule: research servers feed context, execution servers require mandate +
signature. The research layer literally cannot emit a trade instruction, so
there's no path from "a blog said X" to "a transaction exists."

Full writeup 👇
@OOBEonSol @SteveCapitalOS @acedatacloud
```

---

## Thread 5 — MultiHopper統合（※アプリ内MCP Workspace確認後に確定）

> ⚠️ MultiHopperは公開開発者ドキュメントが未公開（docs.multihopper.com は
> V0.15 beta、"developer docs are coming soon"）。
> **実インターフェースをSteve内のMCP Workspaceで確認してから本文を確定すること。**
> 下記は骨子。実際に動かした内容に差し替える。

```
1/
Agent treasury management is the unglamorous problem nobody demos.

Everyone shows the trade. Nobody shows what happens to the proceeds.

I wired @Multihopper into my Steve Capital agent to handle exactly that. 🧵
@OOBEonSol @SteveCapitalOS
```

```
2/
The setup: routing is non-custodial, programmable, and screened
(TRM Labs risk screening sits in the path).

So an agent can distribute assets across wallets and contracts with
configurable routes — without the routing layer ever holding the funds.
```

```
3/  [実装後に差し替え]
What I built: <実際のルーティング構成>
 — 宛先: <実在の宛先と、その実需>
 — ロジック: <条件・閾値・頻度>
 — 目的: <なぜその配分が必要か>
```

```
4/
One thing I was careful about: circular transfers and self-transfers are
explicitly excluded from this challenge, and rightly so.

If a route exists only to create volume, it isn't a workflow. Every
destination in mine has a reason to receive funds.
```

```
5/  [実装後に差し替え]
Transactions: <Solana Explorer リンク>

Writeup + config 👇
@Multihopper @OOBEonSol @SteveCapitalOS
```

---

## Thread 6 — 総括・学び（最終週、動画添付で1.75x狙い）

```
1/
30 days building an autonomous capital agent on Solana.

Not a "my bot made N%" thread — the returns aren't the interesting part.

Here's what actually changed how I think about agent design. 🧵
@OOBEonSol @SteveCapitalOS
```

```
2/
Lesson 1: autonomy is a spectrum, and the useful part is the narrow end.

The agent I trust is the one that can research freely, propose precisely,
and execute only inside a mandate I set.

Unbounded autonomy isn't a feature. It's an unpriced liability.
```

```
3/
Lesson 2: the boundary has to be structural, not behavioural.

"The agent is instructed not to exceed X" is a prompt.
"The agent has no key and the tx is simulated and previewed before you sign"
is an architecture.

Only one of those survives a bad day.
```

```
4/
Lesson 3: research and execution must be separable.

My research layer physically cannot emit a trade. Not because I told it not
to — because its output type is observations and risk flags.

Make the unsafe action unrepresentable.
```

```
5/
Lesson 4: if it's metered, log receipts synchronously.

Every billable call, written to an append-only ledger at return time, with
the server's task_id and trace_id. Proof generated, never retyped.
```

```
6/
Lesson 5 (the uncomfortable one): most "agent" demos are a key in a trench coat.

Ask of any agent product: can it sign without me? If yes, you don't have an
agent. You have a custodian with good branding.

Full build + code 👇
@OOBEonSol @SteveCapitalOS
```

---

## 投稿スケジュール（30日想定）

| 週 | 投稿 | 狙うXP |
|---|---|---|
| W1 | Thread 1（基礎）+ Follow Steve + Quote Steve | ~1,550 |
| W1–2 | Thread 2（自作プロジェクト公開） | ~1,500 |
| W2 | Thread 3（運用規律） | ~1,500 |
| W3 | Thread 4（MCP合成・統合コンテンツ1.5x） | ~1,500 |
| W3–4 | Thread 5（MultiHopper統合・実装後） | ~1,500 |
| W4 | Thread 6（総括・**動画添付で1.75x**） | ~1,750 |
| 毎日 | Daily engagement ×30 | 1,200 |
| 随時 | Trade with Steve ×5 / Token launch ×1 / Product feedback ×2 | ~1,200 |
| | **合計目安** | **≈ 11,700 XP** |

現リーダーボード首位 ≈ 9,655 XP。**資本をほぼ使わずに上回れる試算。**
