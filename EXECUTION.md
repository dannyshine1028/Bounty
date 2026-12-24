# 実行手順書 — あなたが操作する部分

> 私（Claude）は**送金・取引・購入・アカウント作成・SNS投稿・最終提出を代行できません**。
> 以下はあなたが実行する手順を、**最適な順序で**並べたものです。
> 各ステップの成果物は私が作成済み、または作成できます。

---

## Phase 0 — 着手前の確認（資金を動かす前に必ず）

**0-1. Discord で以下を質問**（https://discord.gg/eM6SaDKBf）

```
Hi! A few questions about the Superteam "$500 Autonomous Capital Agent" bounty:

1. Which Arena season's XP counts for this challenge? The /arena page showed
   Season 2 as ended Dec 24 2026 UTC — does the bounty score on Season 2, or
   on a following season?
2. What are the exact challenge start and end dates / submission deadline?
3. The listing sidebar and the "Reward Structure" section show different prize
   breakdowns — which is authoritative?
4. Can multiple members of one team each submit individually, or is it one
   submission per team?
5. For the Ace side-track, how is a "paid" request distinguished from one
   funded by free trial credits, for verification purposes?
```

**0-2. カストディ構成の確認** — Steve は非カストディアル（エージェントは未署名txを組むだけ、
閾値超はブラウザウォレット署名必須）と文書化されているが、**入金前に自分の目で確認**すること。

**⛔ 0-1 の回答が来るまで、Phase 2 以降の資金投入は保留推奨。**

---

## Phase 1 — 無料でできる準備（今すぐ着手可）

| # | 作業 | 成果物 |
|---|---|---|
| 1-1 | Superteam Earn アカウント作成 / ログイン | — |
| 1-2 | X で `@OOBEonSol` `@SteveCapitalOS` をフォロー | **Follow Steve = 25 XP** |
| 1-3 | Steve Capital にサインイン（https://steve.oobeprotocol.ai）<br>Solanaウォレット(SIWS) / Google / X のいずれか | owner wallet 紐付け |
| 1-4 | agent wallet のアドレスを控える（ワークスペースに表示） | 提出用 |
| 1-5 | **read-only リクエストで動作確認**<br>例: "Show the available Phoenix perpetual markets and explain the data you used. Do not prepare a trade." | 動作理解 |
| 1-6 | MCP Workspace を開き、**MultiHopper MCP の実インターフェースを確認**<br>（公開docsが無いためここでしか分からない） | Thread 5 の確定材料 |
| 1-7 | Ace Data Cloud 登録（https://platform.acedata.cloud）<br>→ `/console/applications` → General application → **API Key取得** | `ACEDATACLOUD_API_TOKEN` |

**1-8. ローカル検証（無料・ネットワーク不使用）**

```bash
cd steve-alpha-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run.py offline
```

---

## Phase 2 — 少額の資金投入（Phase 0 の回答後）

| # | 作業 | 金額 | 注意 |
|---|---|---|---|
| 2-1 | Ace クレジット購入 | 最小額でOK | **トライアル枠では要件を満たさない**。Stripe/Alipay/WeChat/USDC(Solana/Base)対応 |
| 2-2 | agent wallet へ入金 | **20 USDC**（最低要件ちょうど） | 入金は明示的な送金。サインインだけでは入金されない。送信元=owner wallet / 宛先=agent wallet を必ず目視確認 |
| 2-3 | ガス用 SOL を少量 | 少額 | — |
| 2-4 | マンデート設定（上限・スリッページ・レバレッジoff） | — | 閾値は厳しめに。「上げるのは後でできる」 |

> ⚠️ **新興プラットフォームへの実資金投入です。最低額から始め、余剰資金のみを使うこと。**

**2-5. Ace のキー検証（課金1回のみ）**

```bash
cp .env.example .env     # ACEDATACLOUD_API_TOKEN= に貼る
python run.py probe
```

404 が出たら `.env` の `ACE_SEARCH_PATH` を修正、または MCP サーバ経由に切替:
```bash
claude mcp add --transport http --scope user serp https://serp.mcp.acedata.cloud/mcp
```

---

## Phase 3 — Ace トラック要件の達成（有料5リクエスト）

```bash
python run.py cycle     # 1サイクル = 課金5件（SERP×3 + 画像×1 + TTS×1）
python run.py report    # 証跡テーブル生成
```

- `evidence/ACE_EVIDENCE.md` に **task_id / trace_id 付きの証跡表**が生成される
- **5件に満たない場合はもう1サイクル**回す（表が警告を出す）
- **残高のビフォー/アフターをスクショ**（＝有料であることの裏付け）

> 💡 2サイクル回して余裕を持たせるのを推奨（1件が後から否認されても要件を維持できる）

---

## Phase 4 — コンテンツ投下（XPの主エンジン）

原稿は `content/threads.md` に6本用意済み。**週次スケジュールもそこに記載**。

| 順 | 投稿 | 備考 |
|---|---|---|
| 1 | Thread 1（非カストディアル設計） | 技術的信頼の確立。最初に出す |
| 2 | Thread 2（Steve Alpha Desk公開） | コード公開リンクを添付 |
| 3 | Thread 3（従量課金APIの運用規律） | 実体験ベース＝強い |
| 4 | Thread 4（MCP合成） | Integration content 1.5x |
| 5 | Thread 5（MultiHopper統合） | **1-6 で実装を確認してから確定** |
| 6 | Thread 6（総括） | **動画添付で 1.75x** |

**毎日**: Daily engagement（like + repost + 意味のあるリプライ）= 40 XP/日 × 30日

**全投稿で `@OOBEonSol` `@SteveCapitalOS` をタグ。** パートナー回は該当タグも追加。

---

## Phase 5 — オンチェーン活動（幅を作る。量は追わない）

| 作業 | XP | 方針 |
|---|---:|---|
| Trade with Steve ×5 | 180×5 = 900 | **少額**。Jupiter/Orca のスワップなど。量ではなく「意味のある単発」 |
| Token launch ×1 | 150 | Steve Launchpad。コスト確認後 |
| Product feedback ×2 | 75+×2 | 実際に使って気づいた点を具体的に。質でボーナス |
| Quote Steve ×4 | 25–100 | 中身のある引用 |

> ⛔ **絶対にやらないこと**: ウォッシュトレード / 自己取引 / 循環送金 / 人工的出来高 /
> エンゲージメント購入。TRM Labs + OOBE の検証で除外され、全体が失格になり得る。
> チーム参加時も**メンバー間で資金を回さない**。

---

## Phase 6 — 提出

Superteam Earn の提出フォームに以下を揃える:

### メイントラック
- [ ] agent wallet アドレス
- [ ] Arena XP のスクリーンショット / プロフィールリンク
- [ ] 活動エビデンス（tx署名 / Solana Explorer リンク）
- [ ] 全X投稿のリンク（`@OOBEonSol` `@SteveCapitalOS` タグ済み）
- [ ] プロジェクトリンク（Steve Alpha Desk のリポジトリ）

### MultiHopper トラック
- [ ] agent wallet アドレス
- [ ] 適格ルーティングの tx 署名 / Explorer リンク
- [ ] X投稿リンク（`@Multihopper` タグ、ルーティングロジックと目的を説明）

### Ace トラック
- [ ] MCP接続の証跡
- [ ] **有料5リクエストの証跡** → `evidence/ACE_EVIDENCE.md` + 残高ビフォー/アフター
- [ ] プロジェクト説明 / デモ → `steve-alpha-desk/README.md`
- [ ] X投稿リンク（`@acedatacloud` タグ）

---

## チーム運用（約10名の場合）

**前提**: Phase 0-1 の Q4（個別提出可否）の回答次第で戦略が変わる。

**個別提出が可能な場合**（残り58枠に対し複数の矢）:
| 役割 | 人数 | 担当 |
|---|---:|---|
| エージェント/ワークフロー実装 | 2 | SAP MCP、マンデート設計 |
| MultiHopper統合 | 1 | MCP Workspace経由の実装 |
| Ace統合 | 1 | パイプライン運用、証跡管理 |
| コンテンツ | 3 | スレッド執筆・動画制作 |
| コミュニティ | 1 | Discord貢献、新規ビルダー紹介 |
| 提出オペ | 1 | エビデンス集約、フォーム記入 |

各自が独立したウォレット・独立した実活動を持つこと。**互いの間で資金を回さない。**

**1件のみの場合**: 全員で1つの提出物の質を最大化（動画・チュートリアルの作り込みに人員を寄せる）。

---

## 現在の成果物一覧

| パス | 内容 | 状態 |
|---|---|---|
| `STRATEGY.md` | 勝ち筋・XP経済の分析 | ✅ 完成 |
| `steve-alpha-desk/` | Ace統合プロジェクト（動作確認済） | ✅ 完成 |
| `steve-alpha-desk/README.md` | Ace提出用プロジェクト説明 | ✅ 完成 |
| `content/threads.md` | 技術スレッド×6＋投稿計画 | ✅ 完成（Thread 5のみ実装後に確定） |
| `EXECUTION.md` | 本書 | ✅ 完成 |
