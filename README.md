# news-catchup

SWE のホットトピックを毎朝 15 件（本編 12 ＋ Explore 3）の要約として Obsidian で受け取る仕組み。
設計と構築手順は [tech-news-system-blueprint.md](tech-news-system-blueprint.md) を参照。

## 流れ

| 段階 | 実行（GitHub Actions。Mac は不要） | 時刻（ロンドン時間） | 出力 |
|---|---|---|---|
| 集める | `curate.yml` の中で、今日の収集データがなければ `scripts/collect.sh` を実行（手動の取り直しは `collect.yml`） | Digest 作成の直前 | `inbox/matcha/YYYY-MM-DD.md` |
| 絞る | `curate.yml` → `scripts/curate.sh daily`（Claude Code が `daily-curation.md` を実行）→ 画像埋め込み → Pages 公開 | 05:37〜13:37 の毎時に確認し、今日の Digest がなければ作る | `Digest/YYYY-MM-DD.md` |
| 育てる | `curate.yml` → `scripts/curate.sh weekly`（`weekly-review.md`） | 日曜 20:07〜（毎時確認、未作成なら作る） | `Weekly/YYYY-Www.md`、`wiki/tech/` |
| 朝の入口 | 日次処理が Digest と一緒に「今日の 2 本と問いへの一問」を書き、Claude の定期タスク「モーニングブリーフ」がそれを GitHub から読んで載せる | 08:20 | `_system/news/brief.md` |
| 👍/👎 | サイトのボタン（`site-src/vote.js`）が GitHub の Digest を直接書き換える | いつでも | https://benjamin-taro.github.io/news-catchup/ |
| Obsidian 同期 | Mac の launchd → `scripts/publish.sh`（pull と、Obsidian での 👍/👎 の push） | 8:30・10:00・13:00・19:00・23:00 | — |

## ディレクトリ

```
_system/news/
  interests.md        関心キーワードと重み（選別の設定はここだけ）
  questions.md        いま答えを持っていない問いと今の見立て（会話で記事を引くときの出発点）
  feedback-log.md     週次集計の履歴
  runlog.md           実行ログ
  prompts/            キュレーションの手順書（curate.sh が読む）
_system/matcha/
  config.yaml         Matcha の設定（フィード・google_news_keywords）
inbox/matcha/         Matcha の生データ（Git 管理外）
Digest/               日次ダイジェスト（読むのはここだけ）
Weekly/               週次まとめ
wiki/                 Obsidian 用の知識ノート（下記）
```

## 日々の使い方

- `Digest/` の当日ファイルを読み、気になったものだけ 👍 / 👎 にチェックを付ける。
- 週 1 回、`interests.md` の「提案」欄を見て、採用するものを上のセクションに移す。

## 会話で記事を引く（問いリスト）

このリポジトリで `claude` を起動し、`/question Q1` か「Q1 について最近の記事で見立てはどう動くか」と聞くと、
Claude が `_system/news/questions.md` の問いと見立てを読み、候補ログ・Digest・wiki から関係する記事を引いて、
見立てを支持するものと揺らすものに分けて出す。手順と約束は `CLAUDE.md`。

- 問いと見立ては `_system/news/questions.md` に自分で書く。見立てが変わったらその場で直す（履歴は git が持つ）。
- 検索は `python3 scripts/find_articles.py <語…>`（`--terms` で候補ログのキーワード一覧、`--topic` で話題コード、`--days 0` で全期間）。
- 設計の経緯は `docs/question-layer-design.md`。

## Matcha（収集）

- 設定：`_system/matcha/config.yaml`（launchd の `~/Library/LaunchAgents/com.yuki.matcha.plist` がこのファイルを `-c` で指定）
- 既読 DB：`~/.config/matcha/matcha.db`（Git 管理外。消すと既読がリセットされる）
- ログ：`/tmp/matcha.out.log`、`/tmp/matcha.err.log`
- 手動実行：`launchctl kickstart gui/$(id -u)/com.yuki.matcha`（`scripts/collect.sh` 経由。取得エラーがあれば最大 3 回取り直し、件数が最も多い結果を残す）

## 公開（GitHub Pages）

- `scripts/publish.sh`：`scripts/add_images.py` で Digest に OGP 画像を埋め込み、変更があれば commit・push する。
  launchd の `~/Library/LaunchAgents/com.yuki.news-publish.plist` から 1 日 5 回実行（ログ：`/tmp/news-publish.*.log`）。
- push されると GitHub Actions（`.github/workflows/pages.yml`）が `scripts/build_site.py` でサイトを作り、Pages に公開する。
- サイトの入口には月別と話題別の一覧がある。月別ページ（`month-YYYY-MM.html`）と話題ページ（`topic-<話題コード>.html`）は、
  候補ログの `topic`・`topic2` で記事を分け、「👍 だけ」や話題のボタンで絞り込める（`site-src/browse.js`）。
- 手動で公開：`launchctl kickstart gui/$(id -u)/com.yuki.news-publish`
- ローカルでサイトを確認：`python3 scripts/build_site.py && open _site/index.html`

## キュレーション（Claude Code）

- `scripts/curate.sh daily|weekly`：Claude Code を非対話モードで起動し、手順書を実行する。終わったら `scripts/publish.sh` で公開する。
  - 許可するツールは Read / Write / Edit / Glob / Grep / WebFetch / WebSearch だけ（Bash は禁止、`--permission-mode dontAsk`）。
- launchd：`com.yuki.news-daily`（平日 8:00）、`com.yuki.news-weekly`（日曜 20:00）。ログは `/tmp/news-daily.log`、`/tmp/news-weekly.log`。
- 取りこぼした日や作り直したいとき：`launchctl kickstart gui/$(id -u)/com.yuki.news-daily`
  （その日の Digest がすでにあれば skip する。作り直すときは先に `Digest/YYYY-MM-DD.md` を消す）

## 分析用の記録（候補ログ）

- 日次の処理は、落とした記事も含めた全候補を `_system/news/candidates/YYYY-MM-DD.jsonl` に記録する
  （フィード・検索キーワード・話題・種類・点数・採否・Digest での番号）。
- Google News はキーワードごとに 1 フィードに分けてある（`_system/matcha/config.yaml`）。どのキーワードが効いたかを区別するため。
- 集計：`python3 scripts/source_stats.py --by feed|keyword|topic|type|publisher [--days 28]`
  （集めた件数 → Digest に載った件数 → 👍/👎）。フィードやキーワードを入れ替える根拠にする。
- データが 4 週間ほどたまったら、👍/👎 を目的変数にした回帰で、採点の重みとキーワード候補を見直す。

## 知識ノート（wiki/）

👍 を付けた記事を、Obsidian のリンク・プロパティ・Bases でつないで積み上げる。入口は `wiki/Home.md`。

| フォルダ | 中身 | 誰が書くか |
|---|---|---|
| `wiki/articles/` | 記事ノート（1 記事 = 1 ノート）。プロパティに日付・種類・トピック・登場する企業や人物 | `scripts/build_wiki.py` が 👍 の記事から自動で作る（既存のノートは書き換えない） |
| `wiki/topics/` | トピックノート。「現状のまとめ」「論点と立場」「問い」 | 週次レビューが書き直す。「自分の考え」は自分で書く |
| `wiki/questions/` | 問いノート（`_system/news/questions.md` の問いごとに 1 つ）。「揺らす記事」「支持する記事」が溜まる | ノートは自分で作る。記事は週次レビューが足す。「自分の考え」は自分で書く |
| `wiki/entities/` | 企業・人物・製品のノート | 雛形はスクリプト、「概要」は週次レビュー |
| `wiki/views/` | Bases の一覧（関連記事・直近 7 日・トピック別 など） | 固定 |

- 記事ノートは、Digest が更新されるたび（サイトのボタン・Obsidian での 👍）に `wiki.yml` と `publish.sh` が作る。
- トピックと登場する企業・人物は、候補ログ（`_system/news/candidates/`）の `topic`・`topic2`・`entities` から取る。
  候補ログがない 10/4 以前の分は `_system/news/wiki-backfill.json`。
- グラフビューは種類ごとに色分けしてある（`.obsidian/graph.json`）。
- 注意：このリポジトリは Public なので、`wiki/` に書いた「自分の考え」も公開される。

## 週次の集計と回帰（Weekly）

- `scripts/weekly_stats.py`：話題・キーワード・フィード（検索キーワード）ごとの「集めた件数 → 載った件数 → 👍/👎」と、
  👍/👎 を話題・種類・フィード・言語で説明するロジスティック回帰をまとめる。週次レビューの直前にワークフローが実行する。
  - `_system/news/stats/YYYY-Www.md`：Weekly の「数字で見る今週」にそのまま載る表
  - `_system/news/model.json`：回帰の係数。日次の採点が補正に使う（最大 ±15 点）
- `_system/news/watchlist.md`：週次レビューが決めた来週のキュレーション方針（追う話題・抑える話題・足りていない話題）。
  日次の採点が読み、「追う話題」に当たる記事を加点する。毎週上書きされる。
- 週次レビューは、`wiki/` の「自分の考え」「自分のメモ」も読み、方針と基準に反映する。
- 基準の見直しは自動：週次レビューが `interests.md`（1 週に 2 件まで）と Google News の検索キーワード（追加 1・削除 1 まで）を自分で書き換え、
  `interests.md` の「変更履歴」と Weekly の「今週変えた基準」に記録する。動かしたくない項目は `interests.md` の「固定」に書く。
  書き換え後の設定は `scripts/check_config.py` が検証し、壊れていれば元に戻す。
- 候補ログの `terms`（表記をそろえたキーワード）が、キーワード別の集計の元になる。10/4 以前の分は手で付けたもの（`"backfill": true`）。
- **書き手の学習**：候補ログの `author`（なければ URL やタイトルから割り出す）で、X のアカウントや note・Zenn などのクリエイターごとの成績を `weekly_stats.py` が出す。
  4 週で 2 件以上載り 👍 2 以上の書き手は、週次レビューが `interests.md` の「注目の書き手」（日次で +8 点）に足し、
  その人だけを拾う専用フィード（note の RSS、Zenn/Qiita のフィード、X は Google News の `site:x.com/<ハンドル>` 検索）を `config.yaml` に「# 書き手」の印付きで足す（合計 8 本まで）。
  4 週に 1 件も載らなくなった書き手は外す。手で足したい書き手は「注目の書き手」と「固定」に、見たくない書き手は Exclude に「書き手：<名前>」と書く。
