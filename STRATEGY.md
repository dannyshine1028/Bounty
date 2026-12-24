# 勝ち筋 — OOBE Steve Capital バウンティ ($500)

> 対象: [Build an Autonomous Capital Agent on Solana & Compete for $500 in Rewards](https://superteam.fun/earn/listing/build-an-autonomous-capital-agent-on-solana-and-compete-for-dollar500-in-rewards)
> 作成: 2026-12-24

---

## 結論：これは「取引量」ではなく「コンテンツ」で勝つ案件

Steve Arena の実際のミッション表を調査した結果、**XP単価がコンテンツに極端に偏っている**ことが判明した。これが本案件の勝敗を決める。

### 実測されたXP経済（steve.oobeprotocol.ai/arena/missions, /docs/agents/xp-missions）

| ミッション | XP | ブースト | 実効XP |
|---|---:|---:|---:|
| **Technical thread** | 250–1,000+ | **2.0x** | **最大 2,000+** |
| Video content | — | **1.75x** | 乗数 |
| Integration content | — | **1.5x** | 乗数 |
| Token launch | 150 | — | 150 |
| Trade with Steve | 120 | 1.5x | 180 |
| Product feedback | 75 (base) | 裁量ボーナス | 75+ |
| Daily engagement | 40 | — | 40 |
| Quote Steve | 25–100 | — | 25–100 |
| Follow Steve | 25 | — | 25 |

- リーダーボード首位は **約 9,655 XP**（2位 8,335 / 3位 7,700）
- Season 2 プール 850 USDC（バウンティ $500 とは別枠）
- 「Browse all 10 missions」とあり、未確認のミッションが残り数件ある

### 決定的な比較

**1本の技術スレッド（最大2,000XP）= 取引11回分（180XP×11）。**

取引で10,000XPを積むには約55回の実取引が必要 → 資本・リスク・ウォッシュ疑義の3重苦。
技術スレッドなら **5〜8本で同等**。しかも資本はほぼ不要で、審査基準の
「Quality of Execution」「Social Engagement & Community Contribution」にも同時に効く。

さらに公式審査基準は **"Trading or launch volume alone will not determine the winners"** と明記。
出来高path は設計上そもそも勝ち筋ではない。

---

## 取りにいくプライズ（優先順位）

| 優先 | 標的 | 賞金 | 根拠 |
|---|---|---:|---|
| ◎ | **Aceトラック 1位** | 75 USDC | 要件が最軽量（有料5リクエスト＋有用プロジェクト＋投稿1本）。ニッチで競合が薄い |
| ◎ | **メイン上位**（XP経由） | 50–125 USDC | 技術スレッド2.0xでXP首位を狙える。資本不要 |
| ○ | **MultiHopper ベスト統合** | 25 USDC | 出来高でなく創造性/実装品質の審査。資本不要 |
| ✕ | MultiHopper 出来高系 | 60/40 USDC | 資本集約＋循環除外リスク。**狙わない** |

**現実的ターゲット: $150–225**（投入資本 ≒ 20 USDC + Aceクレジット + ガス代）

---

## コア設計：1本のプロジェクトで3トラック同時取り

バラバラに作らない。**「Steve Alpha Desk」1本**を、3トラック全部の提出物にする。

```
                 ┌──────────────────────────────┐
                 │   Steve Alpha Desk           │
                 │   (自律リサーチ→実行→配分)   │
                 └──────────────────────────────┘
                    │           │            │
        ┌───────────┘           │            └───────────┐
        ▼                       ▼                        ▼
 ① Ace MCP                ② SAP MCP               ③ MultiHopper MCP
 serp_google_search ×3    Jupiter / Kamino        トレジャリー配分
 nano-banana 画像 ×1      少額・マンデート下       サブ金庫へルーティング
 fish TTS ナレーション ×1
        │                       │                        │
        ▼                       ▼                        ▼
   Aceトラック適格         メイン「実行品質」        MultiHopper統合
   (有料5件達成)           + Trade with Steve       ベスト統合賞
        │                       │                        │
        └───────────┬───────────┴────────────────────────┘
                    ▼
         技術スレッド (2.0x) + 動画 (1.75x) + 統合コンテンツ (1.5x)
                    ▼
              XPリーダーボード上位 → メイン上位
```

**この1本が、Ace有料5件を自然に満たし、MultiHopper統合の実需になり、
同時に最高XP単価の技術コンテンツの題材になる。**

---

## 調査で確定した技術仕様

### Ace Data Cloud（最も確度が高い／実装可能）
- API base: `https://api.acedata.cloud` / 認証: `Authorization: Bearer <ACEDATACLOUD_API_TOKEN>`
- APIキー取得: https://platform.acedata.cloud/console/applications → General application
- **MCPサーバ（ホスト型）**: `https://<service>.mcp.acedata.cloud/mcp`（serp / nanobanana / fish 等で確認）
  - Claude Code: `claude mcp add --transport http --scope user serp https://serp.mcp.acedata.cloud/mcp`
- **MCP（ローカル stdio）**: PyPI `mcp-serp`, `mcp-nanobanana-pro`, `mcp-fish` を `uvx` 起動、env に `ACEDATACLOUD_API_TOKEN`
- SERPツール: `serp_google_search`, `serp_google_news`, `serp_google_images`, `serp_google_videos`, `serp_google_places`, `serp_google_maps` ほか
  - ※ `serp_list_*` 系の参照ツールは **クレジットを消費しない** → 有料カウントに入らない
- 画像（検証済REST）: `POST /nano-banana/images` → `/nano-banana/tasks` をポーリング。約 0.28 credits/枚
- 音声: Fish Audio。MCP `fish_generate_audio` / SDK `client.fish.generate(...)`
- SDK: Python `pip install acedatacloud` / TS `@acedatacloud/sdk`
- 支払い: Stripe・Alipay・WeChat・**オンチェーンUSDC（Solana/Base）**

> ⚠️ **トライアル口座は課金リクエストを同時1件しか実行できない**（超過は HTTP 429 `too_many_requests`）。
> → パイプラインは**必ず直列実行**。タイムアウト時は再送せず `task_id` を照会。

### Steve Capital / SAP MCP
- SAP MCP エンドポイント: `https://mcp.sap.oobeprotocol.ai/mcp`（type: http, Stream HTTP）
  ```json
  {"mcpServers": {"sap": {"type": "http", "url": "https://mcp.sap.oobeprotocol.ai/mcp"}}}
  ```
- 390+ ツール（Jupiter / Meteora / Kamino / Pump.fun ほか）／ゲートウェイは鍵を保持しない
- サインイン: Solanaウォレット(SIWS) / Google / X
- **ウォレットは2つ**: owner wallet（認証・資金元）と agent wallet（Steveが生成）
- 非カストディアル: エージェントは**未署名トランザクションを組むだけ**。シミュレーションゲートを通り、
  閾値超は必ずブラウザウォレットでの署名が要る（"There is no third path"）
- 入金は明示的な送金（サインインだけでは入金されない）

### MultiHopper
- **公開開発者ドキュメントが存在しない**（docs.multihopper.com は V0.15 beta、"developer docs are coming soon"）
- → 統合は **Steve Capital アプリ内の MCP Workspace 経由でのみ**確認可能
- TRM Labs リスクスクリーニング搭載（循環・自己送金は除外対象）

---

## XP積み上げ計画（目標 10,000+ XP）

| 施策 | 単価 | 回数 | 小計 |
|---|---:|---:|---:|
| 技術スレッド（2.0x適用） | ~1,500 | 6 | **9,000** |
| Daily engagement | 40 | 30 | 1,200 |
| Trade with Steve（1.5x） | 180 | 5 | 900 |
| Token launch | 150 | 1 | 150 |
| Product feedback | 75+ | 2 | 150+ |
| Quote Steve | 25–100 | 4 | 100–400 |
| Follow Steve | 25 | 1 | 25 |
| | | **合計** | **≈ 11,500+ XP** |

首位 9,655 XP を上回る水準。**資本投入は最小限（20 USDC + Aceクレジット）**のまま到達できる。

---

## 失格回避（最優先ガードレール）

公式に除外と明記されているもの:
- ウォッシュトレード / 自己取引 / 循環トランザクション / 人工的出来高
- 購入したエンゲージメント

**ルール**: ルーティングは必ず実在の宛先・実需で行う。取引は少額でも「意味のある」単発にする。
TRM Labs + OOBE の検証を通る前提で設計する。チームで参加する場合、互いの間で資金を回さない。

---

## 要確認事項（着手前にDiscordで確認）

1. **Arena Season の扱い** — Season 2 が「Ended Dec 24, 2026 UTC」との表示あり。本バウンティ（30日/発表1/10）がどのSeasonのXPで採点されるか
2. チャレンジの**正確な開始日・提出締切**（リスティング本文に明示なし）
3. 賞金内訳の不一致（サイドバー vs Reward Structure）
4. **チームメンバーの個別提出可否**（残り58枠に対し複数の矢を打てるか）
5. Ace の「有料リクエスト」判定方法（トライアルクレジット由来と区別する方法が未公開）
6. MultiHopper MCP の実インターフェース（アプリ内 MCP Workspace で確認）

Discord: https://discord.gg/eM6SaDKBf
