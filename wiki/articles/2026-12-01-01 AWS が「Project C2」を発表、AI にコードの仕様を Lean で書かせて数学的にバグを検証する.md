---
type: article
day: 2026-12-01
vote: up
score: 86
kind: 製品・発表
source: "Publickey"
url: "https://www.publickey1.jp/blog/26/awsproject_c2ailean.html"
main_topic: "[[AI と開発者の働き方]]"
topics:
  - "[[AI と開発者の働き方]]"
entities:
  - "[[AWS]]"
  - "[[Lean]]"
digest: "[[Digest/2026-12-01]]"
digest_rank: 1
---

# AWS が「Project C2」を発表、AI にコードの仕様を Lean で書かせて数学的にバグを検証する

![](https://www.publickey1.jp/2026/projectc2ann01.png)

> [!summary] 一言で
> AWS が re:Invent で、AI エージェントが仕様とコードから Lean のプログラムを作り、モデル検査で実コードとの食い違いを探す「Project C2」を発表した。

- AWS は過去 1 か月に、Amazon Aurora・DynamoDB・EC2 のバグを発見・修正したとしている。
- 広く使われているオープンソースのデータベース・ストレージ 22 種に適用し、再現できるバグを約 800 件見つけた（競合状態、スレッドセーフ性、分散システムの整合性など）。
- 流れは「エージェントが振る舞いを割り出す → Lean で記述 → 境界付きモデル検査で実コードと照合 → 残った不一致を実コードのテストで確かめ、修正案まで作る」。現時点は一部の顧客向けで、順次拡大の予定。

> [!tip] So what
> 「仕様の読み取り」から「実在の確認」までを機械側が回す実例で、レビューや運用判断が人に残るという見立て（Q1）の「残る」側に当たる。ただし数字は AWS 自身の発表で、第三者による測定は記事にない。

**トピック**：[[AI と開発者の働き方]]
**登場**：[[AWS]]、[[Lean]]
**出典**：[Publickey](https://www.publickey1.jp/blog/26/awsproject_c2ailean.html)（[[Digest/2026-12-01|2026-12-01 の Digest]] 1 番）

## 自分のメモ
<!-- 読んで考えたことを書く欄です。Claude は書き換えません -->
