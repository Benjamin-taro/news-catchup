#!/usr/bin/env python3
"""Digest/*.md（と Weekly/*.md）から GitHub Pages 用の静的サイトを _site/ に生成する。

ページ：
    index.html            入口（月別・話題別への入口と、最近 7 日の Digest）
    YYYY-MM-DD.html       日ごとの Digest
    month-YYYY-MM.html    月ごとの記事一覧（話題・👍 で絞り込める）
    topic-<code>.html     話題ごとの記事一覧（話題は候補ログの topic / topic2）

使い方:
    python3 scripts/build_site.py                 # リポジトリ直下の Digest/ Weekly/ -> _site/
    python3 scripts/build_site.py --root DIR --out OUT

標準ライブラリのみ。リンクはすべて相対パス（project page の /news-catchup/ 配下でも動く）。
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

sys.dont_write_bytecode = True  # scripts/__pycache__ を書き換えない
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_wiki import TOPICS  # noqa: E402  話題コード → 表示名（wiki のトピックノート名と同じ）

SITE_TITLE = "Tech Digest"
WEEKDAYS = "月火水木金土日"
RECENT_DAYS = 7  # 入口に並べる日数。それより前は月別ページから辿る

# ---------------------------------------------------------------------------
# inline markdown
# ---------------------------------------------------------------------------

INLINE_RE = re.compile(
    r"!\[(?P<ialt>[^\]]*)\]\((?P<isrc>[^)\s]+)\)"
    r"|\[(?P<text>[^\]]+)\]\((?P<href>[^)\s]+)\)"
    r"|\*\*(?P<bold>.+?)\*\*"
    r"|`(?P<code>[^`]+)`"
    r"|(?P<url>https?://[^\s<>()（）]+)"
)


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def safe_url(url: str) -> str:
    """http(s)・相対 URL のみ通す。javascript: などは # に置き換える。"""
    u = url.strip()
    scheme = urlparse(u).scheme.lower()
    if scheme and scheme not in ("http", "https", "mailto"):
        return "#"
    return u


def ext_link(href: str, inner_html: str, cls: str = "") -> str:
    href = safe_url(href)
    attrs = f' class="{cls}"' if cls else ""
    if href.startswith(("http://", "https://")):
        attrs += ' target="_blank" rel="noopener noreferrer"'
    return f'<a href="{esc(href)}"{attrs}>{inner_html}</a>'


def inline(text: str) -> str:
    out: list[str] = []
    pos = 0
    for m in INLINE_RE.finditer(text):
        out.append(esc(text[pos:m.start()]))
        if m.group("isrc") is not None:
            out.append(
                f'<img src="{esc(safe_url(m.group("isrc")))}" alt="{esc(m.group("ialt"))}" '
                'loading="lazy" referrerpolicy="no-referrer" class="inline-img">'
            )
        elif m.group("href") is not None:
            out.append(ext_link(m.group("href"), inline(m.group("text"))))
        elif m.group("bold") is not None:
            out.append(f"<strong>{inline(m.group('bold'))}</strong>")
        elif m.group("code") is not None:
            out.append(f"<code>{esc(m.group('code'))}</code>")
        else:
            url = m.group("url")
            out.append(ext_link(url, esc(url)))
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def strip_inline(text: str) -> str:
    """見出しなどをプレーンテキスト化（markdown 記号を落とす）。"""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return text.strip()


# ---------------------------------------------------------------------------
# block markdown（フォールバック用の簡易レンダラ）
# ---------------------------------------------------------------------------

LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
CHECK_RE = re.compile(r"^\[( |x|X)\]\s+(.*)$")


def render_markdown(lines: list[str]) -> str:
    out: list[str] = []
    para: list[str] = []
    list_tag: str | None = None
    in_code = False
    code: list[str] = []
    table: list[str] = []

    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
            para = []

    def close_list():
        nonlocal list_tag
        if list_tag:
            out.append(f"</{list_tag}>")
            list_tag = None

    def flush_table():
        nonlocal table
        if not table:
            return
        rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in table]
        rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
        if rows:
            out.append('<div class="table-wrap"><table>')
            head, *body = rows
            out.append("<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead>")
            out.append("<tbody>")
            for r in body:
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            out.append("</tbody></table></div>")
        table = []

    for raw in lines:
        line = raw.rstrip("\n")
        if in_code:
            if line.strip().startswith("```"):
                out.append("<pre><code>" + esc("\n".join(code)) + "</code></pre>")
                code, in_code = [], False
            else:
                code.append(line)
            continue
        s = line.strip()
        if s.startswith("```"):
            flush_para(); close_list(); flush_table()
            in_code = True
            continue
        if s.startswith("|"):
            flush_para(); close_list()
            table.append(s)
            continue
        flush_table()
        if not s:
            flush_para(); close_list()
            continue
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s):
            flush_para(); close_list()
            out.append("<hr>")
            continue
        hm = re.match(r"^(#{1,6})\s+(.*)$", s)
        if hm:
            flush_para(); close_list()
            lvl = min(len(hm.group(1)) + 1, 6)  # h1 はページタイトルに使うので 1 段下げる
            out.append(f"<h{lvl}>{inline(hm.group(2))}</h{lvl}>")
            continue
        if s.startswith(">"):
            flush_para(); close_list()
            out.append(f"<blockquote>{inline(s.lstrip('>').strip())}</blockquote>")
            continue
        lm = LIST_RE.match(line)
        if lm:
            flush_para()
            tag = "ol" if lm.group(2)[0].isdigit() else "ul"
            if list_tag != tag:
                close_list()
                out.append(f"<{tag}>")
                list_tag = tag
            body = lm.group(3)
            cm = CHECK_RE.match(body)
            if cm:
                mark = "☑" if cm.group(1).lower() == "x" else "☐"
                out.append(f'<li class="task">{mark} {inline(cm.group(2))}</li>')
            else:
                out.append(f"<li>{inline(body)}</li>")
            continue
        if list_tag:
            close_list()
        para.append(s)
    if in_code:
        out.append("<pre><code>" + esc("\n".join(code)) + "</code></pre>")
    flush_para(); close_list(); flush_table()
    return "\n".join(out)


# ---------------------------------------------------------------------------
# digest parser
# ---------------------------------------------------------------------------

@dataclass
class Item:
    rank: int
    title: str
    image: str | None = None
    summary: str = ""
    points: list[str] = field(default_factory=list)
    sowhat: str = ""
    links: list[tuple[str, str]] = field(default_factory=list)
    score: int | None = None
    reason: str = ""
    up: bool = False
    down: bool = False
    explore: bool = False
    extra: list[str] = field(default_factory=list)
    topic: str = ""   # 候補ログの topic（話題コード）
    topic2: str = ""  # 候補ログの topic2

    @property
    def topics(self) -> list[str]:
        out: list[str] = []
        for t in (self.topic, self.topic2):
            if t and t not in out:
                out.append(t)
        return out

    @property
    def domain(self) -> str:
        for _, url in self.links:
            host = urlparse(url).hostname or ""
            if host:
                return host.removeprefix("www.")
        return ""


@dataclass
class Digest:
    date: dt.date
    path: Path
    meta: dict[str, str] = field(default_factory=dict)
    title: str = ""
    preamble: list[str] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    stack: list[tuple[str, str, str]] = field(default_factory=list)  # (title, url, text)
    stack_extra: list[str] = field(default_factory=list)
    sections: list[tuple[str, list[str]]] = field(default_factory=list)  # 未知の ## セクション


FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
ITEM_H_RE = re.compile(r"^(\d+)[.)]\s*(.*)$")
IMG_LINE_RE = re.compile(r"^!\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)$")
LABEL_RE = re.compile(r"^\*\*(一言で|So what|Sowhat|so what)\*\*\s*[：:]\s*(.*)$", re.I)
VOTE_RE = re.compile(r"^[-*]\s*\[( |x|X)\]\s*(👍|👎)")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
STACK_RE = re.compile(r"^[-*]\s+\[([^\]]+)\]\(([^)\s]+)\)\s*(?:[—–:-]+\s*)?(.*)$")
SCORE_RE = re.compile(r"^(\d+)\s*点$")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = FM_RE.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip("\"'")
    return meta, text[m.end():]


def parse_links_line(item: Item, line: str) -> None:
    body = line.lstrip("🔗").strip()
    parts = [p.strip() for p in re.split(r"[｜|]", body)]
    item.links.extend(LINK_RE.findall(parts[0]))
    rest = []
    for p in parts[1:]:
        if not p:
            continue
        sm = SCORE_RE.match(p)
        if sm and item.score is None:
            item.score = int(sm.group(1))
        else:
            rest.append(p)
    item.reason = " ｜ ".join(rest)


def parse_item(rank: int, title: str, lines: list[str], explore: bool) -> Item:
    item = Item(rank=rank, title=title.strip(), explore=explore)
    current = None  # 続き行の吸収先 ("summary" / "sowhat" / "point")
    for raw in lines:
        s = raw.strip()
        if not s or re.fullmatch(r"-{3,}", s):
            current = None
            continue
        im = IMG_LINE_RE.match(s)
        if im and item.image is None:
            item.image = im.group(1)
            current = None
            continue
        lm = LABEL_RE.match(s)
        if lm:
            if lm.group(1) == "一言で":
                item.summary, current = lm.group(2), "summary"
            else:
                item.sowhat, current = lm.group(2), "sowhat"
            continue
        vm = VOTE_RE.match(s)
        if vm:
            checked = vm.group(1).lower() == "x"
            if vm.group(2) == "👍":
                item.up = checked
            else:
                item.down = checked
            current = None
            continue
        if s.startswith("🔗"):
            parse_links_line(item, s)
            current = None
            continue
        if re.match(r"^[-*+]\s+", s):
            item.points.append(re.sub(r"^[-*+]\s+", "", s))
            current = "point"
            continue
        # 続き行（行折り返し）
        if current == "summary":
            item.summary += s
        elif current == "sowhat":
            item.sowhat += s
        elif current == "point" and raw.startswith((" ", "\t")):
            item.points[-1] += s
        else:
            item.extra.append(raw)
            current = None
    return item


def load_topics(cand_dir: Path, date: dt.date) -> dict[int, tuple[str, str]]:
    """候補ログから {Digest 番号: (topic, topic2)} を返す。ログがなければ空。"""
    path = cand_dir / f"{date.isoformat()}.jsonl"
    out: dict[int, tuple[str, str]] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
            rank = int(row["rank"])
        except (ValueError, KeyError, TypeError):
            continue
        out.setdefault(rank, (row.get("topic") or "", row.get("topic2") or ""))
    return out


def parse_digest(path: Path, date: dt.date) -> Digest:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    meta, body = parse_frontmatter(text)
    d = Digest(date=date, path=path, meta=meta)

    # ## 単位でセクションに分割
    blocks: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in body.split("\n"):
        hm = re.match(r"^##\s+(.*)$", line)
        if hm and not line.startswith("###"):
            blocks.append((hm.group(1).strip(), []))
        else:
            blocks[-1][1].append(line)

    explore = False
    for heading, lines in blocks:
        if heading is None:
            for ln in lines:
                t = re.match(r"^#\s+(.*)$", ln)
                if t and not d.title:
                    d.title = t.group(1).strip()
                elif ln.strip() and not re.fullmatch(r"-{3,}", ln.strip()):
                    d.preamble.append(ln)
            continue
        im = ITEM_H_RE.match(heading)
        plain = strip_inline(heading)
        if im:
            d.items.append(parse_item(int(im.group(1)), im.group(2), lines, explore))
        elif "explore" in plain.lower() and len(plain) < 30:
            explore = True
            rest = [ln for ln in lines if ln.strip() and not re.fullmatch(r"-{3,}", ln.strip())]
            if rest:
                d.sections.append((heading, rest))
        elif "stack" in plain.lower():
            for ln in lines:
                sm = STACK_RE.match(ln.strip())
                if sm:
                    d.stack.append((sm.group(1), sm.group(2), sm.group(3).strip()))
                elif ln.strip() and not re.fullmatch(r"-{3,}", ln.strip()):
                    d.stack_extra.append(ln)
        else:
            d.sections.append((heading, lines))
    return d


# ---------------------------------------------------------------------------
# HTML rendering
# ---------------------------------------------------------------------------

def fmt_date(d: dt.date) -> str:
    return f"{d.year}年{d.month}月{d.day}日（{WEEKDAYS[d.weekday()]}）"


def fmt_md(d: dt.date) -> str:
    return f"{d.month}月{d.day}日（{WEEKDAYS[d.weekday()]}）"


def month_key(d: dt.date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def month_label(key: str) -> str:
    y, m = key.split("-")
    return f"{int(y)}年{int(m)}月"


def month_file(key: str) -> str:
    return f"month-{key}.html"


def topic_label(code: str) -> str:
    return TOPICS.get(code, code)


def topic_file(code: str) -> str:
    return "topic-" + re.sub(r"[^A-Za-z0-9_-]", "_", code) + ".html"


WEEK_NAME_RE = re.compile(r"^(\d{4})-W(\d{1,2})$")
BARE_WEEK_RE = re.compile(r"(?<![0-9A-Za-z/_-])W(\d{1,2})(?![0-9A-Za-z（(])")


def week_start(year: int, week: int) -> dt.date | None:
    try:
        return dt.date.fromisocalendar(year, week, 1)
    except ValueError:
        return None


def week_span(start: dt.date) -> str:
    """週の開始日（月曜）から '12/7〜12/13' を作る。"""
    end = start + dt.timedelta(days=6)
    return f"{start.month}/{start.day}〜{end.month}/{end.day}"


def annotate_weeks(text: str, year: int, week: int) -> str:
    """本文中の 'W47' に開始日を添えて 'W47（11/16〜）' にする。年は、その Weekly の週から近いほうに合わせる。"""
    def repl(m: re.Match) -> str:
        n = int(m.group(1))
        y = year - 1 if n - week > 26 else year + 1 if week - n > 26 else year
        s = week_start(y, n)
        if not s:
            return m.group(0)
        if m.start() > 0 and text[m.start() - 1] in "（(":  # 「（W47）」は括弧を重ねず「（W47・11/16〜）」に
            return f"{m.group(0)}・{s.month}/{s.day}〜"
        return f"{m.group(0)}（{s.month}/{s.day}〜）"
    return BARE_WEEK_RE.sub(repl, text)


def hue_of(s: str) -> int:
    return int(hashlib.md5((s or "x").encode()).hexdigest()[:4], 16) % 360


def placeholder(domain: str) -> str:
    label = domain or "no image"
    return (
        f'<div class="ph" style="--h:{hue_of(domain)}" aria-hidden="true">'
        f'<span class="ph-domain">{esc(label)}</span></div>'
    )


def media(image: str | None, domain: str, cls: str = "media") -> str:
    ph = placeholder(domain)
    if not image:
        return f'<div class="{cls}">{ph}</div>'
    return (
        f'<div class="{cls}">{ph}'
        f'<img src="{esc(safe_url(image))}" alt="" loading="lazy" decoding="async" '
        'referrerpolicy="no-referrer" onerror="this.remove()"></div>'
    )


def render_item(it: Item) -> str:
    p = [f'<article class="card{" card-explore" if it.explore else ""}" id="item-{it.rank}">']
    p.append(media(it.image, it.domain))
    p.append('<div class="card-body">')
    p.append(f'<div class="card-head"><span class="rank">{it.rank:02d}</span>'
             f'<h2 class="card-title">{inline(it.title)}</h2></div>')
    votes = []
    if it.up:
        votes.append('<span class="vote vote-up" title="👍 済み">👍</span>')
    if it.down:
        votes.append('<span class="vote vote-down" title="👎 済み">👎</span>')
    if it.summary:
        p.append(f'<p class="summary">{inline(it.summary)}</p>')
    if it.points:
        p.append('<ul class="points">' + "".join(f"<li>{inline(x)}</li>" for x in it.points) + "</ul>")
    if it.extra:
        p.append(f'<div class="extra">{render_markdown(it.extra)}</div>')
    if it.sowhat:
        p.append(f'<div class="sowhat"><span class="sowhat-label">So what</span>'
                 f'<p>{inline(it.sowhat)}</p></div>')
    foot = []
    if it.links:
        chips = "".join(ext_link(u, esc(t), "chip") for t, u in it.links)
        foot.append(f'<div class="chips">{chips}</div>')
    meta = [f'<a class="tag" href="{esc(topic_file(t))}">{esc(topic_label(t))}</a>' for t in it.topics]
    if it.score is not None:
        meta.append(f'<span class="score"><b>{it.score}</b>点</span>')
    if it.reason:
        meta.append(f'<span class="reason">{inline(it.reason)}</span>')
    meta.extend(votes)
    if meta:
        foot.append('<div class="meta">' + "".join(meta) + "</div>")
    if foot:
        p.append('<footer class="card-foot">' + "".join(foot) + "</footer>")
    # 👍/👎 ボタン。GitHub トークンを登録したブラウザでだけ vote.js が表示する
    p.append(f'<div class="vote-bar" data-rank="{it.rank}" hidden>'
             '<button type="button" class="vote-btn" data-vote="👍" aria-pressed="false">👍 <span>Good</span></button>'
             '<button type="button" class="vote-btn" data-vote="👎" aria-pressed="false">👎 <span>Bad</span></button>'
             "</div>")
    p.append("</div></article>")
    return "\n".join(p)


def page(title: str, body: str, description: str = "", digest_path: str = "", browse: bool = False) -> str:
    vote = (f'<script src="vote.js" data-digest="{esc(digest_path)}" defer></script>' if digest_path else "")
    if browse:
        vote += '<script src="browse.js" defer></script>'
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="color-scheme" content="light dark">
<meta name="referrer" content="no-referrer">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700;900&family=Noto+Serif+JP:wght@700;900&display=swap">
<link rel="stylesheet" href="style.css">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ctext y='.9em' font-size='90'%3E%F0%9F%93%B0%3C/text%3E%3C/svg%3E">
</head>
<body>
<header class="site-header"><div class="wrap">
<a class="brand" href="index.html">{SITE_TITLE}<span>毎朝のテックニュース</span></a>
<nav class="site-nav" aria-label="一覧"><a href="index.html#months">月別</a><a href="index.html#topics">話題別</a></nav>
</div></header>
<main class="wrap">
{body}
</main>
<footer class="site-footer"><div class="wrap">Generated {esc(dt.datetime.now().strftime('%Y-%m-%d %H:%M'))} · <a href="index.html">一覧へ</a> · <a href="settings.html">👍/👎 の設定</a></div></footer>
{vote}
</body>
</html>
"""


def day_nav(prev: Digest | None, nxt: Digest | None) -> str:
    left = (f'<a class="nav-prev" href="{prev.date.isoformat()}.html">← {esc(fmt_date(prev.date))}</a>'
            if prev else '<span class="nav-prev disabled">← 前の日</span>')
    right = (f'<a class="nav-next" href="{nxt.date.isoformat()}.html">{esc(fmt_date(nxt.date))} →</a>'
             if nxt else '<span class="nav-next disabled">次の日 →</span>')
    return f'<nav class="day-nav">{left}<a class="nav-home" href="index.html">一覧</a>{right}</nav>'


def render_day(d: Digest, prev: Digest | None, nxt: Digest | None) -> str:
    b = [day_nav(prev, nxt)]
    stats = []
    if d.meta.get("input"):
        stats.append(f"収集 {esc(d.meta['input'])} 件")
    if d.meta.get("selected"):
        stats.append(f"選定 {esc(d.meta['selected'])} 件")
    b.append('<section class="hero">'
             f'<p class="eyebrow"><a href="{month_file(month_key(d.date))}">{esc(month_label(month_key(d.date)))}</a>'
             f' · {esc(d.date.isoformat())}</p>'
             f'<h1>{esc(fmt_date(d.date))}</h1>'
             + (f'<p class="stats">{" · ".join(stats)}</p>' if stats else "")
             + "</section>")
    if d.preamble:
        cls = "notice" if not d.items else "preamble"
        b.append(f'<div class="{cls}">{render_markdown(d.preamble)}</div>')

    main_items = [i for i in d.items if not i.explore]
    explore_items = [i for i in d.items if i.explore]
    if main_items:
        b.append('<section class="grid">' + "\n".join(render_item(i) for i in main_items) + "</section>")
    if explore_items:
        b.append('<section class="explore"><div class="section-head"><h2>🧭 Explore</h2>'
                 '<p>ふだんの関心の外から、あえて拾った話題</p></div>'
                 '<div class="grid">' + "\n".join(render_item(i) for i in explore_items) + "</div></section>")
    for heading, lines in d.sections:
        if any(ln.strip() for ln in lines):
            b.append(f'<section class="misc"><h2>{inline(heading)}</h2>{render_markdown(lines)}</section>')
    if d.stack or d.stack_extra:
        rows = "".join(
            f'<li>{ext_link(u, esc(t))}<span>{inline(x)}</span></li>' for t, u, x in d.stack
        )
        b.append('<section class="stack"><h2>🔧 Stack メモ</h2>'
                 + (f"<ul>{rows}</ul>" if rows else "")
                 + (render_markdown(d.stack_extra) if d.stack_extra else "")
                 + "</section>")
    if not d.items and not d.preamble and not d.sections and not d.stack:
        b.append('<div class="notice"><p>この日のダイジェストは空です。</p></div>')
    b.append(day_nav(prev, nxt))
    heads = " / ".join(strip_inline(i.title) for i in d.items[:3])
    return page(f"{d.date.isoformat()} | {SITE_TITLE}", "\n".join(b), heads, f"Digest/{d.date.isoformat()}.md")


def render_day_card(d: Digest, lead: bool = False) -> str:
    first = d.items[0] if d.items else None
    c = [f'<a class="day-card{" lead" if lead else ""}" href="{d.date.isoformat()}.html">']
    c.append(media(first.image if first else None, first.domain if first else "", "media"))
    c.append('<div class="day-body">')
    c.append(f'<p class="eyebrow">{esc(d.date.isoformat())}</p><h2>{esc(fmt_date(d.date))}</h2>')
    if d.items:
        c.append('<ol class="heads">' + "".join(
            f'<li><span class="rank">{it.rank:02d}</span>{esc(strip_inline(it.title))}</li>'
            for it in d.items[:3]) + "</ol>")
        more = len(d.items) - 3
        if more > 0:
            c.append(f'<p class="more">ほか {more} 件</p>')
    else:
        msg = strip_inline(" ".join(ln.strip() for ln in d.preamble)) or "記事なし"
        c.append(f'<p class="more warn">{esc(msg[:120])}</p>')
    c.append("</div></a>")
    return "".join(c)


def count_line(items: list[Item]) -> str:
    return f"{len(items)} 件 · 👍 {sum(it.up for it in items)}"


def topic_counts(items: list[Item]) -> list[tuple[str, int]]:
    """話題ごとの件数（topic と topic2 の両方を数える）を多い順に。"""
    c = Counter(t for it in items for t in it.topics)
    return sorted(c.items(), key=lambda kv: (-kv[1], list(TOPICS).index(kv[0]) if kv[0] in TOPICS else 99))


def render_row(d: Digest, it: Item, show_date: bool, skip_topic: str = "") -> str:
    """一覧ページの 1 行。押すとその日の Digest のカードへ飛ぶ。skip_topic の話題タグは出さない（話題ページ用）。"""
    meta = []
    if show_date:
        meta.append(f'<span class="row-date">{esc(f"{d.date.month}/{d.date.day}（{WEEKDAYS[d.date.weekday()]}）")}</span>')
    meta.append(f'<span class="row-rank">#{it.rank:02d}</span>')
    if it.explore:
        meta.append('<span class="tag tag-explore">Explore</span>')
    meta.extend(f'<span class="tag">{esc(topic_label(t))}</span>' for t in it.topics if t != skip_topic)
    if it.up:
        meta.append('<span class="vote" title="👍 済み">👍</span>')
    if it.down:
        meta.append('<span class="vote" title="👎 済み">👎</span>')
    cls = "row row-down" if it.down and not it.up else "row"
    return (f'<li class="{cls}" data-topics="{esc(" ".join(it.topics))}" data-up="{1 if it.up else 0}">'
            f'<a class="row-link" href="{d.date.isoformat()}.html#item-{it.rank}">'
            + media(it.image, it.domain, "thumb")
            + '<div class="row-body">'
            + f'<p class="row-meta">{"".join(meta)}</p>'
            + f'<h3 class="row-title">{esc(strip_inline(it.title))}</h3>'
            + (f'<p class="row-sum">{esc(strip_inline(it.summary))}</p>' if it.summary else "")
            + "</div></a></li>")


def render_group(head_html: str, rows: list[str]) -> str:
    return (f'<section class="group"><h2 class="group-head">{head_html}'
            f'<span class="group-count">{len(rows)} 件</span></h2>'
            f'<ul class="rows">{"".join(rows)}</ul></section>')


def filter_bar(counts: list[tuple[str, int]] | None) -> str:
    """絞り込みのボタン列。browse.js が動いたときだけ表示する。"""
    btns = ['<button type="button" class="chip" data-up aria-pressed="false">👍 だけ</button>']
    for code, n in counts or []:
        btns.append(f'<button type="button" class="chip" data-topic="{esc(code)}" aria-pressed="false">'
                    f'{esc(topic_label(code))}<b>{n}</b></button>')
    return ('<div class="filter-bar" hidden><div class="chips">' + "".join(btns) + "</div>"
            '<p class="filter-status" role="status"></p></div>')


def pager(prev: tuple[str, str] | None, nxt: tuple[str, str] | None) -> str:
    """(href, label) で前後のページへのナビを作る。"""
    left = (f'<a class="nav-prev" href="{esc(prev[0])}">← {esc(prev[1])}</a>' if prev
            else '<span class="nav-prev disabled">←</span>')
    right = (f'<a class="nav-next" href="{esc(nxt[0])}">{esc(nxt[1])} →</a>' if nxt
             else '<span class="nav-next disabled">→</span>')
    return f'<nav class="day-nav">{left}<a class="nav-home" href="index.html">一覧</a>{right}</nav>'


def render_month(key: str, days: list[Digest], prev_key: str | None, next_key: str | None) -> str:
    """月ページ。days は新しい順。"""
    items = [it for d in days for it in d.items]
    nav = pager((month_file(prev_key), month_label(prev_key)) if prev_key else None,
                (month_file(next_key), month_label(next_key)) if next_key else None)
    b = [nav,
         '<section class="hero"><p class="eyebrow">Monthly</p>'
         f'<h1>{esc(month_label(key))}</h1>'
         f'<p class="stats">{len(days)} 日分 · {count_line(items)}</p></section>',
         filter_bar(topic_counts(items))]
    for d in days:
        if not d.items:
            continue
        head = f'<a href="{d.date.isoformat()}.html">{esc(fmt_md(d.date))}</a>'
        b.append(render_group(head, [render_row(d, it, False) for it in d.items]))
    b.append(nav)
    return page(f"{month_label(key)} | {SITE_TITLE}", "\n".join(b),
                f"{month_label(key)}の記事一覧", browse=True)


def render_topic(code: str, entries: list[tuple[Digest, Item]], all_counts: list[tuple[str, int]]) -> str:
    """話題ページ。entries は新しい順。月ごとに区切る。"""
    items = [it for _, it in entries]
    b = ['<nav class="day-nav"><a class="nav-home" href="index.html#topics">← 話題の一覧</a></nav>',
         '<section class="hero"><p class="eyebrow">Topic</p>'
         f'<h1>{esc(topic_label(code))}</h1>'
         f'<p class="stats">{count_line(items)}'
         + (f" · {entries[-1][0].date.isoformat()} 〜 {entries[0][0].date.isoformat()}" if entries else "")
         + "</p></section>",
         filter_bar(None)]
    groups: dict[str, list[str]] = {}
    for d, it in entries:
        groups.setdefault(month_key(d.date), []).append(render_row(d, it, True, code))
    for key, rows in groups.items():
        b.append(render_group(f'<a href="{month_file(key)}">{esc(month_label(key))}</a>', rows))
    others = "".join(f'<a class="chip" href="{esc(topic_file(c))}">{esc(topic_label(c))}<b>{n}</b></a>'
                     for c, n in all_counts if c != code)
    if others:
        b.append(f'<section class="browse"><h2>ほかの話題</h2><div class="chips">{others}</div></section>')
    return page(f"{topic_label(code)} | {SITE_TITLE}", "\n".join(b),
                f"話題「{topic_label(code)}」の記事一覧", browse=True)


def render_index(digests: list[Digest], weeklies: list[tuple[str, str]],
                 months: list[tuple[str, list[Digest]]], counts: list[tuple[str, int]]) -> str:
    """入口。digests と months は新しい順。"""
    items = [it for d in digests for it in d.items]
    b = ['<section class="hero"><p class="eyebrow">Daily archive</p><h1>テックニュースの毎朝ダイジェスト</h1>'
         f'<p class="stats">{len(digests)} 日分 · {count_line(items)}</p></section>']
    if months:
        tiles = []
        for key, days in months:
            m_items = [it for d in days for it in d.items]
            top = "・".join(topic_label(c) for c, _ in topic_counts(m_items)[:3])
            tiles.append(f'<a class="month-card" href="{month_file(key)}">'
                         f'<h3>{esc(month_label(key))}</h3>'
                         f'<p>{len(days)} 日分 · {count_line(m_items)}</p>'
                         + (f'<p class="month-top">{esc(top)}</p>' if top else "")
                         + "</a>")
        b.append(f'<section class="browse" id="months"><h2>月別</h2><div class="month-grid">{"".join(tiles)}</div></section>')
    if counts:
        chips = "".join(f'<a class="chip" href="{esc(topic_file(c))}">{esc(topic_label(c))}<b>{n}</b></a>'
                        for c, n in counts)
        b.append(f'<section class="browse" id="topics"><h2>話題別</h2><div class="chips">{chips}</div></section>')
    if weeklies:
        chips = "".join(f'<a class="chip" href="{esc(fn)}">{esc(weekly_chip(name))}<b>{esc(name.split("-")[-1])}</b></a>'
                        for name, fn in weeklies)
        b.append(f'<section class="weekly-list"><h2>Weekly</h2><div class="chips">{chips}</div></section>')
    recent = digests[:RECENT_DAYS]
    if recent:
        cards = "\n".join(render_day_card(d, i == 0) for i, d in enumerate(recent))
        b.append(f'<section class="recent"><h2>最近の Digest</h2><div class="day-grid">{cards}</div>')
        if len(digests) > RECENT_DAYS:
            older = month_key(digests[RECENT_DAYS].date)
            b.append(f'<p class="more-link"><a href="{month_file(older)}">それより前の日は月別から →</a></p>')
        b.append("</section>")
    else:
        b.append('<div class="notice"><p>まだダイジェストがありません。</p></div>')
    return page(SITE_TITLE, "\n".join(b), "毎朝のテックニュースダイジェスト")


def weekly_chip(name: str) -> str:
    """一覧のボタンの文字。'2026-W50' → '12/7〜12/13'（形が違えばそのまま）。"""
    m = WEEK_NAME_RE.match(name)
    start = week_start(int(m.group(1)), int(m.group(2))) if m else None
    return week_span(start) if start else name


def render_weekly(name: str, path: Path) -> str:
    meta, body = parse_frontmatter(path.read_text(encoding="utf-8").replace("\r\n", "\n"))
    lines = body.split("\n")
    title = name
    for i, ln in enumerate(lines):
        m = re.match(r"^#\s+(.*)$", ln)
        if m:
            title = strip_inline(m.group(1))
            lines = lines[:i] + lines[i + 1:]
            break
    eyebrow = "Weekly"
    wm = WEEK_NAME_RE.match(name)
    start = week_start(int(wm.group(1)), int(wm.group(2))) if wm else None
    if start:
        # 週番号だけでは日付が分からないので、見出しは期間で出し、本文の「W47」にも開始日を添える
        eyebrow = f"Weekly · {esc(name)}"
        if title in (name, f"Weekly {name}"):
            title = f"Weekly {start.year}年 {week_span(start)}"
        lines = [annotate_weeks(ln, int(wm.group(1)), int(wm.group(2))) for ln in lines]
    content = (f'<nav class="day-nav"><a class="nav-home" href="index.html">一覧</a></nav>'
               f'<section class="hero"><p class="eyebrow">{eyebrow}</p><h1>{esc(title)}</h1></section>'
               f'<article class="prose">{render_markdown(lines)}</article>')
    return page(f"{title} | {SITE_TITLE}", content)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def render_settings() -> str:
    body = """<section class="hero"><p class="eyebrow">Settings</p><h1>👍/👎 の設定</h1></section>
<div class="settings">
<p>この端末で 👍/👎 を押せるようにするには、GitHub のトークンを登録します。トークンはこのブラウザの中にだけ保存され、GitHub 以外には送られません。</p>
<ol>
<li>GitHub → Settings → Developer settings → <b>Fine-grained tokens</b> → Generate new token</li>
<li>Repository access：<b>Only select repositories</b> → <code>news-catchup</code></li>
<li>Permissions → Repository permissions → <b>Contents：Read and write</b>（ほかは不要）</li>
<li>発行された <code>github_pat_…</code> を下に貼って保存</li>
</ol>
<form id="token-form">
<input id="token-input" type="password" autocomplete="off" placeholder="github_pat_..." aria-label="GitHub トークン">
<div class="settings-actions"><button type="submit" class="vote-btn">保存して確認</button>
<button type="button" id="token-clear" class="vote-btn">この端末から削除</button></div>
</form>
<p id="token-status" class="token-status" role="status"></p>
</div>"""
    return page(f"設定 | {SITE_TITLE}", body, "👍/👎 ボタンの設定").replace(
        "</body>", '<script src="vote.js" data-settings="1" defer></script>\n</body>')


def build(root: Path, out: Path) -> list[Digest]:
    digest_dir = root / "Digest"
    weekly_dir = root / "Weekly"
    css_src = Path(__file__).resolve().parent.parent / "site-src" / "style.css"
    if (root / "site-src" / "style.css").exists():
        css_src = root / "site-src" / "style.css"

    digests: list[Digest] = []
    for p in sorted(digest_dir.glob("*.md")) if digest_dir.is_dir() else []:
        try:
            date = dt.date.fromisoformat(p.stem)
        except ValueError:
            print(f"skip (not YYYY-MM-DD): {p.name}", file=sys.stderr)
            continue
        d = parse_digest(p, date)
        topics = load_topics(root / "_system" / "news" / "candidates", date)
        for it in d.items:
            it.topic, it.topic2 = topics.get(it.rank, ("", ""))
        digests.append(d)
    digests.sort(key=lambda d: d.date)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copyfile(css_src, out / "style.css")
    shutil.copyfile(css_src.parent / "vote.js", out / "vote.js")
    shutil.copyfile(css_src.parent / "browse.js", out / "browse.js")
    (out / "settings.html").write_text(render_settings(), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")

    for i, d in enumerate(digests):
        prev = digests[i - 1] if i > 0 else None
        nxt = digests[i + 1] if i + 1 < len(digests) else None
        (out / f"{d.date.isoformat()}.html").write_text(render_day(d, prev, nxt), encoding="utf-8")

    weeklies: list[tuple[str, str]] = []
    for p in sorted(weekly_dir.glob("*.md"), reverse=True) if weekly_dir.is_dir() else []:
        fn = "weekly-" + re.sub(r"[^A-Za-z0-9_-]", "_", p.stem) + ".html"
        (out / fn).write_text(render_weekly(p.stem, p), encoding="utf-8")
        weeklies.append((p.stem, fn))

    newest_first = list(reversed(digests))

    months: dict[str, list[Digest]] = {}
    for d in newest_first:
        months.setdefault(month_key(d.date), []).append(d)
    keys = list(months)  # 新しい順
    for i, key in enumerate(keys):
        older = keys[i + 1] if i + 1 < len(keys) else None
        newer = keys[i - 1] if i > 0 else None
        (out / month_file(key)).write_text(render_month(key, months[key], older, newer), encoding="utf-8")

    by_topic: dict[str, list[tuple[Digest, Item]]] = {}
    for d in newest_first:
        for it in d.items:
            for t in it.topics:
                by_topic.setdefault(t, []).append((d, it))
    counts = topic_counts([it for d in digests for it in d.items])
    for code, entries in by_topic.items():
        (out / topic_file(code)).write_text(render_topic(code, entries, counts), encoding="utf-8")

    (out / "index.html").write_text(render_index(newest_first, weeklies, list(months.items()), counts),
                                     encoding="utf-8")
    return digests


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    repo = Path(__file__).resolve().parent.parent
    ap.add_argument("--root", type=Path, default=repo, help="Digest/ と Weekly/ を含むディレクトリ")
    ap.add_argument("--out", type=Path, default=None, help="出力先（既定: <root>/_site）")
    a = ap.parse_args()
    out = a.out or a.root / "_site"
    digests = build(a.root, out)
    for d in digests:
        print(f"{d.date}: {len(d.items)} items, {len(d.stack)} stack")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
