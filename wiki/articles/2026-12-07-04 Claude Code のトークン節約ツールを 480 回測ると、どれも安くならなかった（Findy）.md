---
type: article
day: 2026-12-07
vote: up
score: 72
kind: 調査・データ
source: "Findy Tech Blog"
url: "https://tech.findy.co.jp/entry/2026/12/07/070000"
main_topic: "[[AI と開発者の働き方]]"
topics:
  - "[[AI と開発者の働き方]]"
entities:
  - "[[Claude Code]]"
digest: "[[Digest/2026-12-07]]"
digest_rank: 4
---

# Claude Code のトークン節約ツールを 480 回測ると、どれも安くならなかった（Findy）

![](https://cdn.image.st-hatena.com/image/scale/3ff962e3da7e49c2a199ddabb2534c80d0e6a44e/backend=imagemagick;version=1;width=1300/https%3A%2F%2Fcdn-ak.f.st-hatena.com%2Fimages%2Ffotolife%2Fs%2Fsontixyou%2F20261204%2F20261204144427.png)

> [!summary] 一言で
> Findy の西村氏が、Claude Code の節約ツールを 8 条件×12 タスク×5 回（計 480 回、費用 109.89 ドル）で A/B 測定し、どの条件も基準より安くならなかったと報告した。

- 基準との費用差は RTK が +3.3%、Semble が +8.8%、CodeGraph が +3.5%。「必ず使う」指示を足した CodeGraph は +23.9%。同じ設定を 2 回測った差が +4.0% で、偶然のばらつきはおよそ ±10%。
- 費用の内訳は、キャッシュ読取がトークンの 95.7% を占めるのに費用は 33.4%。キャッシュ書込（1 時間）は 2.6% のトークンで費用の 35.9%、出力は 0.6% で 20.9%。
- 検索・読込の結果を減らしても、1 タスク約 13 万トークンの送信量の大半（システムプロンプトやツール定義）は減らせない。ツールを使わなくても定義だけで入力が 1,113〜3,761 トークン増えた。

> [!tip] So what
> 外部ツールを足すより、エージェントが迷わず少ないターンで終わるようリポジトリを整えるほうが効くというのが筆者の見立て。ただし 3 リポジトリ・12 タスク・1 人分のログなので、一般化は慎重に。

**トピック**：[[AI と開発者の働き方]]
**登場**：[[Claude Code]]
**出典**：[Findy Tech Blog](https://tech.findy.co.jp/entry/2026/12/07/070000)（[[Digest/2026-12-07|2026-12-07 の Digest]] 4 番）

## 自分のメモ
<!-- 読んで考えたことを書く欄です。Claude は書き換えません -->
