---
type: article
day: 2026-12-03
vote: up
score: 48
kind: 製品・発表
source: "Zenn（shogo_nakamura）"
url: "https://zenn.dev/shogo_nakamura/articles/084132072f2ae7"
main_topic: "[[AI と開発者の働き方]]"
topics:
  - "[[AI と開発者の働き方]]"
entities:
  - "[[Claude Code]]"
digest: "[[Digest/2026-12-03]]"
digest_rank: 13
---

# 人のペースに合わせる AI for Science：予測は結果が入ると自動でロックされる実験ノートアプリ「e-Note」

![](https://res.cloudinary.com/zenn/image/upload/s--OuB8t-Bi--/c_fit%2Cg_north_west%2Cl_text:notosansjp-medium.otf_55:%25E4%25BA%25BA%25E3%2581%25AE%25E3%2583%259A%25E3%2583%25BC%25E3%2582%25B9%25E3%2581%25AB%25E5%2590%2588%25E3%2582%258F%25E3%2581%259B%25E3%2582%258B%2520AI%2520for%2520Science%25EF%25BC%259A%25E5%25AE%259F%25E9%25A8%2593%25E3%2583%258E%25E3%2583%25BC%25E3%2583%2588%25E3%2582%25A2%25E3%2583%2597%25E3%2583%25AA%2520e-Note%2520%25E3%2582%2592%25E4%25BD%259C%25E3%2582%258A%25E3%2581%25BE%25E3%2581%2597%25E3%2581%259F%2Cw_1010%2Cx_90%2Cy_100/g_south_west%2Cl_text:notosansjp-medium.otf_37:%25E5%25BD%25B0%25E5%2590%25BE%2Cx_203%2Cy_121/g_south_west%2Ch_90%2Cl_fetch:aHR0cHM6Ly9saDMuZ29vZ2xldXNlcmNvbnRlbnQuY29tL2EvQUNnOG9jSXhZTEpkRXJBTDdWOTlMNmFER0lzVkVvZ3RkQWVjeVI0NTJwTHRELTNacm9uR0tta3IyZz1zMjUwLWM=%2Cr_max%2Cw_90%2Cx_87%2Cy_95/v1627283836/default/og-base-w1200-v2.png?_a=BACMTiAE)

> [!summary] 一言で
> 研究者向けの実験ノートアプリ e-Note の作者が、AI に任せきりにしない設計を紹介した。

- Tauri v2 と React/TypeScript 製の macOS アプリ（MIT ライセンス）。実験を木構造で管理し、判断理由・問い・予測・結果・考察を縦に並べる。
- 問い・予測・考察は人だけが書き、実行や結果の整理・要約の下書きは Claude Code が担う。予測は結果が入った時点でロックされ日付印が付き、親の考察が空のまま次の実験を作ろうとするとブレーキがかかる（スキップした数は「考察負債」として表示）。
- 現状は macOS 専用・日本語のみで、Claude 連携は利用枠を消費する。

> [!tip] So what
> 判断を人に残す部分をアプリの仕組みで強制する設計の一例。個人開発の作品で、実際の研究現場での効果はまだ示されていない。

**トピック**：[[AI と開発者の働き方]]
**登場**：[[Claude Code]]
**出典**：[Zenn（shogo_nakamura）](https://zenn.dev/shogo_nakamura/articles/084132072f2ae7)（[[Digest/2026-12-03|2026-12-03 の Digest]] 13 番）

## 自分のメモ
<!-- 読んで考えたことを書く欄です。Claude は書き換えません -->
