#!/usr/bin/env python3
"""
build.py -- Smart Beavis & Butt-Head static site generator.

Scans posts/*.txt (COLLABOR8 AI transcript exports), parses each one, and writes
a retro-but-readable static blog into docs/. Pure standard library, no deps.

    python3 build.py

Add a post: drop a .txt file into posts/ (ideally named YYYY-MM-DD-topic.txt),
then re-run this script (or just push -- the GitHub Action rebuilds for you).
See README.md for the transcript format.
"""
from __future__ import annotations

import html
import re
import shutil
import urllib.parse
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"
ASSETS_DIR = ROOT / "assets"
OUT_DIR = ROOT / "docs"
OUT_POSTS_DIR = OUT_DIR / "posts"

SITE_TITLE = "Smart Beavis & Butt-Head"
SITE_TAGLINE = "what if Beavis & Butt-Head were geniuses? (they still say heh heh)"
SITE_EST = "2026"

MARQUEE_LINES = [
    "Heh heh... this rules.",
    "I am the Great Cornholio! I need TP for my bunghole!",
    "Are you threatening me?",
    "Uhhh... are you gonna finish that?",
    "This is like, the smartest thing that ever sucked.",
    "Heh heh, he said 'analysis'.",
]

# ASCII text-art banner for the homepage (the whole point: no images!).
# Two goofy faces, built side-by-side so the columns always line up.
BEAVIS_FACE = r"""
 \\\|///
(  o o  )
   '<'
 \=====/
  BEAVIS
"""

BUTTHEAD_FACE = r"""
  \\|//
(  = =  )
   '~'
 \#####/
BUTT-HEAD
"""


def _side_by_side(a: str, b: str, gap: int = 8) -> str:
    la = a.strip("\n").split("\n")
    lb = b.strip("\n").split("\n")
    wa = max(len(x) for x in la)
    wb = max(len(x) for x in lb)
    la = [x.ljust(wa) for x in la]
    lb = [x.ljust(wb) for x in lb]
    h = max(len(la), len(lb))
    la += [" " * wa] * (h - len(la))
    lb += [" " * wb] * (h - len(lb))
    sep = " " * gap
    return "\n".join(x + sep + y for x, y in zip(la, lb))


ASCII_LOGO = _side_by_side(BEAVIS_FACE, BUTTHEAD_FACE, gap=8)

# Tiny per-speaker ASCII avatars.
AVATARS = {
    "beavis": r""" .--.
( oo )
 |==|
 '--'""",
    "butthead": r""" .--.
( -- )
 |  |
 '~~'""",
    "cornholio": r"""/^^^^\
|o  o|
| <> |
\____/""",
    "consensus": r""" ____
[////]
[////]
'----'""",
    "generic": r""" .--.
( .. )
 |  |
 '--'""",
}

_FAV_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'>"
    "<text y='.9em' font-size='90'>&#129504;</text></svg>"
)
FAVICON = "data:image/svg+xml," + urllib.parse.quote(_FAV_SVG)

SPEAKER_MAX_LEN = 48


# --------------------------------------------------------------------------- #
# Data model
# --------------------------------------------------------------------------- #
@dataclass
class Turn:
    speaker: str
    kind: str          # beavis | butthead | cornholio | consensus | generic
    body_html: str
    text: str          # plain text (for excerpts / word counts)


@dataclass
class Post:
    slug: str
    title: str         # full first line
    topic: str         # part after the em dash (short headline)
    meta: str | None
    date: date | None
    turns: list[Turn] = field(default_factory=list)
    src_name: str = ""

    @property
    def url(self) -> str:
        return f"posts/{self.slug}.html"

    @property
    def date_str(self) -> str:
        return self.date.strftime("%B %d, %Y").replace(" 0", " ") if self.date else ""

    @property
    def word_count(self) -> int:
        return sum(len(t.text.split()) for t in self.turns)

    @property
    def excerpt(self) -> str:
        for t in self.turns:
            words = t.text.split()
            if words:
                snippet = " ".join(words[:34])
                return snippet + ("..." if len(words) > 34 else "")
        return ""


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
def is_shouty(line: str) -> bool:
    """A speaker/section header: SHOUTY, has letters, short, not markdown."""
    s = line.strip()
    if not s or s.startswith("#") or len(s) > SPEAKER_MAX_LEN:
        return False
    if not any(c.isalpha() for c in s):
        return False
    return s == s.upper()


def classify(speaker: str) -> str:
    s = speaker.upper()
    if "CORNHOLIO" in s:
        return "cornholio"
    if "BEAVIS" in s:
        return "beavis"
    if "BUTT" in s:            # BUTTHEAD / BUTT-HEAD
        return "butthead"
    if "CONSENSUS" in s or "REPORT" in s:
        return "consensus"
    return "generic"


def parse_date_str(raw: str) -> date | None:
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%m/%d/%Y", "%d %B %Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def split_topic(title: str) -> str:
    """The short headline is whatever follows the first dash-like separator."""
    for sep in (" — ", " – ", " - ", "—", "–"):
        if sep in title:
            return title.split(sep, 1)[1].strip()
    return title.strip()


def parse_post(path: Path, used_slugs: set[str]) -> Post:
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    # Title = first non-empty line.
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    title = lines[i].strip() if i < len(lines) else path.stem
    rest = lines[i + 1:]

    # First header (SHOUTY line preceded by a blank line, or the very first line).
    first_header = None
    for j, line in enumerate(rest):
        prev_blank = (j == 0) or (not rest[j - 1].strip())
        if is_shouty(line) and prev_blank:
            first_header = j
            break

    if first_header is None:
        preamble, body_lines = rest[:3], rest
    else:
        preamble, body_lines = rest[:first_header], rest[first_header:]

    # Meta (Style/Mode) + Date from the preamble.
    meta = None
    post_date = None
    for line in preamble:
        s = line.strip()
        if not s:
            continue
        m = re.match(r"(?i)^date:\s*(.+)$", s)
        if m:
            post_date = parse_date_str(m.group(1))
            continue
        low = s.lower()
        if meta is None and ("|" in s or low.startswith("style:") or "mode:" in low):
            meta = s

    if post_date is None:
        fm = re.match(r"(\d{4})-(\d{2})-(\d{2})", path.name)
        if fm:
            try:
                post_date = date(int(fm[1]), int(fm[2]), int(fm[3]))
            except ValueError:
                post_date = None

    turns = group_turns(body_lines)

    # Slug from filename, minus any leading date prefix.
    stem = re.sub(r"^\d{4}-\d{2}-\d{2}[-_ ]?", "", path.stem)
    slug = slugify(stem) or slugify(split_topic(title)) or "post"
    base, k = slug, 2
    while slug in used_slugs:
        slug = f"{base}-{k}"
        k += 1
    used_slugs.add(slug)

    return Post(
        slug=slug,
        title=title,
        topic=split_topic(title),
        meta=meta,
        date=post_date,
        turns=turns,
        src_name=path.name,
    )


def group_turns(body_lines: list[str]) -> list[Turn]:
    turns: list[Turn] = []
    speaker: str | None = None
    buf: list[str] = []

    def flush():
        if speaker is not None or any(l.strip() for l in buf):
            spk = speaker or ""
            turns.append(
                Turn(
                    speaker=spk,
                    kind=classify(spk),
                    body_html=render_body(buf),
                    text=plain_text(buf),
                )
            )

    for j, line in enumerate(body_lines):
        prev_blank = (j == 0) or (not body_lines[j - 1].strip())
        if is_shouty(line) and prev_blank:
            flush()
            speaker = line.strip()
            buf = []
        else:
            buf.append(line)
    flush()
    return turns


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


# --------------------------------------------------------------------------- #
# Tiny, safe Markdown-ish rendering
# --------------------------------------------------------------------------- #
def render_inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", out)
    return out


def render_body(lines: list[str]) -> str:
    parts: list[str] = []
    para: list[str] = []
    items: list[str] = []

    def flush_para():
        if para:
            text = " ".join(x.strip() for x in para).strip()
            if text:
                aside = bool(re.match(r"^\*[^*].*[^*]\*$", text)) and "**" not in text
                cls = ' class="aside"' if aside else ""
                parts.append(f"<p{cls}>{render_inline(text)}</p>")
        para.clear()

    def flush_list():
        if items:
            lis = "".join(f"<li>{render_inline(x)}</li>" for x in items)
            parts.append(f"<ul>{lis}</ul>")
        items.clear()

    for raw in lines:
        s = raw.strip()
        if not s:
            flush_para()
            flush_list()
            continue
        hm = re.match(r"^(#{1,6})\s+(.*)$", s)
        if hm:
            flush_para()
            flush_list()
            level = min(len(hm.group(1)) + 2, 6)
            parts.append(f'<h{level} class="md-h">{render_inline(hm.group(2).strip())}</h{level}>')
            continue
        bm = re.match(r"^[\*\-]\s+(.*)$", s)
        if bm:
            flush_para()
            items.append(bm.group(1).strip())
            continue
        flush_list()
        para.append(s)

    flush_para()
    flush_list()
    return "\n".join(parts)


def plain_text(lines: list[str]) -> str:
    out = []
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        s = re.sub(r"^#{1,6}\s+", "", s)
        s = re.sub(r"^[\*\-]\s+", "", s)
        s = s.replace("**", "").replace("`", "")
        s = re.sub(r"\*([^*]+)\*", r"\1", s)
        out.append(s)
    return " ".join(out)


# --------------------------------------------------------------------------- #
# HTML rendering
# --------------------------------------------------------------------------- #
def page(title: str, body: str, *, rel: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="A retro text-art blog where a genius Beavis & Butt-Head argue about dumb stuff.">
<link rel="icon" href="{FAVICON}">
<link rel="stylesheet" href="{rel}style.css">
</head>
<body>
{body}
<script src="{rel}retro.js"></script>
</body>
</html>
"""


def letterize(text: str) -> str:
    """Wrap each character in a span so CSS can do the ransom-note cut-out look."""
    out = []
    for ch in text:
        if ch == " ":
            out.append('<span class="rn-sp"></span>')
        else:
            out.append(f'<span class="rn">{html.escape(ch)}</span>')
    return "".join(out)


def tv_frame() -> str:
    """The ASCII faces, framed inside a crude CRT television (couch-potato motif)."""
    return (
        '<div class="tv">\n'
        '  <div class="tv-screen">\n'
        f'    <pre class="ascii-logo" aria-hidden="true">{html.escape(ASCII_LOGO)}</pre>\n'
        '    <span class="tv-tag">&#9679; NOW WATCHING</span>\n'
        '    <span class="tv-ch">CH 03</span>\n'
        '  </div>\n'
        '  <div class="tv-base"><span class="knob"></span><span class="knob"></span>'
        '<span class="tv-brand">SUXNITH</span></div>\n'
        '</div>'
    )


def site_header(rel: str, *, big: bool) -> str:
    ticker_txt = "  &#9733;  ".join(html.escape(x) for x in MARQUEE_LINES)
    # Duplicated track so the CSS marquee loops seamlessly and is never blank.
    track = f"{ticker_txt}  &#9733;  {ticker_txt}  &#9733;  "
    if big:
        brand = (
            f"{tv_frame()}\n"
            f'<h1 class="site-name ransom">{letterize(SITE_TITLE)}</h1>\n'
            f'<p class="tagline">{html.escape(SITE_TAGLINE)}</p>'
        )
    else:
        brand = (
            f'<a class="home-link" href="{rel}index.html">&#171; back to '
            f'<span class="ransom ransom-sm">{letterize(SITE_TITLE)}</span></a>'
        )
    return f"""<header class="site-head">
{brand}
<div class="ticker"><span class="ticker-badge">MTV</span><div class="ticker-view"><div class="ticker-track">{track}</div></div></div>
</header>"""


def site_footer() -> str:
    return f"""<footer class="site-foot">
<hr class="rainbow">
<p class="counter">You are visitor #<span id="hitcount">00000000</span> &#128064;</p>
<p class="blink construction">*** UNDER CONSTRUCTION ***</p>
<div class="badges">
  <span class="badge">Best viewed in Netscape Navigator 4.0</span>
  <span class="badge">800&#215;600</span>
  <span class="badge">100% text, 0% images</span>
</div>
<p class="tunes"><button id="tunes-btn" type="button">&#9654; play tunes</button></p>
<p class="fineprint">Est. {SITE_EST} &middot; made with a busted keyboard and pure HTML.
Guestbook &amp; counter live in your own browser only. heh heh.</p>
</footer>"""


def guestbook() -> str:
    return """<section class="guestbook" id="guestbook">
<h2 class="neon">&#9997; Sign the Guestbook</h2>
<p class="gb-note">(saved in your browser only &mdash; it's the thought that counts)</p>
<form id="gb-form" autocomplete="off">
  <input id="gb-name" maxlength="32" placeholder="your handle (e.g. xX_cornholio_Xx)" required>
  <textarea id="gb-msg" maxlength="240" rows="2" placeholder="leave a dumb comment..." required></textarea>
  <button type="submit">stamp it &#128221;</button>
</form>
<ul id="gb-entries" class="gb-entries"></ul>
</section>"""


def render_turn(turn: Turn) -> str:
    avatar = AVATARS.get(turn.kind, AVATARS["generic"])
    speaker = html.escape(turn.speaker) if turn.speaker else "&#8203;"
    return f"""<article class="turn turn-{turn.kind}">
<div class="turn-head">
  <pre class="avatar" aria-hidden="true">{html.escape(avatar)}</pre>
  <h3 class="speaker">{speaker}</h3>
</div>
<div class="turn-body">
{turn.body_html}
</div>
</article>"""


def webring(rel: str, prev: Post | None, nxt: Post | None) -> str:
    prev_href = f"{prev.slug}.html" if prev else "#"
    next_href = f"{nxt.slug}.html" if nxt else "#"
    prev_cls = "" if prev else " disabled"
    next_cls = "" if nxt else " disabled"
    return f"""<nav class="webring">
<a class="ring{prev_cls}" href="{prev_href}">&#171; prev</a>
<a class="ring" href="#" id="random-post">&#9734; random</a>
<a class="ring" href="{rel}index.html">home</a>
<a class="ring{next_cls}" href="{next_href}">next &#187;</a>
</nav>"""


def post_meta_chips(post: Post) -> str:
    chips = []
    if post.date_str:
        chips.append(f'<span class="chip chip-date">&#128197; {html.escape(post.date_str)}</span>')
    if post.meta:
        for part in re.split(r"\s*\|\s*", post.meta):
            part = part.strip()
            if part:
                chips.append(f'<span class="chip">{html.escape(part)}</span>')
    chips.append(f'<span class="chip chip-words">{post.word_count} words of galaxy-brain</span>')
    return '<div class="chips">' + "".join(chips) + "</div>"


def build_post_page(post: Post, prev: Post | None, nxt: Post | None) -> str:
    rel = "../"
    turns_html = "\n".join(render_turn(t) for t in post.turns)
    # Post list for the "random" button (relative to this post's dir).
    body = f"""{site_header(rel, big=False)}
<main class="wrap post">
<div class="post-headline">
  <p class="kicker">a COLLABOR8 AI braintrust session presents</p>
  <h1 class="neon post-title">{html.escape(post.topic)}</h1>
  {post_meta_chips(post)}
</div>
<hr class="rainbow">
{turns_html}
{webring(rel, prev, nxt)}
</main>
{site_footer()}"""
    return page(f"{post.topic} — {SITE_TITLE}", body, rel=rel)


def build_index(posts: list[Post]) -> str:
    rel = ""
    cards = []
    for p in posts:
        cards.append(f"""<article class="card">
  <a class="card-title neon" href="{p.url}">{html.escape(p.topic)}</a>
  <div class="card-meta">{('&#128197; ' + html.escape(p.date_str)) if p.date_str else '&#128064; undated'}
    &middot; {p.word_count} words &middot; {len(p.turns)} turns</div>
  <p class="card-excerpt">{html.escape(p.excerpt)}</p>
  <a class="readmore" href="{p.url}">read the whole dumb thing &#187;</a>
</article>""")

    listing = "\n".join(cards) if cards else '<p class="empty">No posts yet. Drop a .txt in <code>posts/</code>. Heh heh.</p>'

    body = f"""{site_header(rel, big=True)}
<main class="wrap home">
<section class="intro">
  <p>Welcome to my web zone. This is where a <strong>galaxy-brained</strong> Beavis
  &amp; Butt-Head sit in a braintrust and argue about profoundly dumb questions in
  profoundly smart words. It's a blog. It's text art. It rules. Heh heh.</p>
</section>
<hr class="rainbow">
<h2 class="neon section-h">&#128220; The Braintrust Archives</h2>
<div class="cards">
{listing}
</div>
<hr class="rainbow">
{guestbook()}
</main>
{site_footer()}"""
    return page(SITE_TITLE, body, rel=rel)


def post_list_script(posts: list[Post], rel: str) -> str:
    urls = [f"{rel}{p.url}" for p in posts]
    arr = ", ".join('"' + u.replace('"', '\\"') + '"' for u in urls)
    return f"<script>window.SBBH_POSTS=[{arr}];</script>"


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #
def build() -> None:
    posts_paths = sorted(POSTS_DIR.glob("*.txt"))
    used_slugs: set[str] = set()
    posts = [parse_post(p, used_slugs) for p in posts_paths]

    # Newest first: dated posts by date desc, then undated by slug desc.
    posts.sort(key=lambda p: (p.date is not None, p.date or date.min, p.slug), reverse=True)

    # Fresh output dir.
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_POSTS_DIR.mkdir(parents=True, exist_ok=True)

    # Copy static assets.
    for name in ("style.css", "retro.js"):
        src = ASSETS_DIR / name
        if src.exists():
            shutil.copy2(src, OUT_DIR / name)

    (OUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # Index.
    index_html = build_index(posts)
    index_html = index_html.replace(
        "</body>", post_list_script(posts, rel="") + "\n</body>"
    )
    (OUT_DIR / "index.html").write_text(index_html, encoding="utf-8")

    # Post pages (with prev/next in reading order = the sorted list).
    for i, post in enumerate(posts):
        nxt = posts[i - 1] if i > 0 else None          # newer
        prev = posts[i + 1] if i + 1 < len(posts) else None  # older
        out = build_post_page(post, prev, nxt)
        out = out.replace(
            "</body>", post_list_script(posts, rel="../") + "\n</body>"
        )
        (OUT_POSTS_DIR / f"{post.slug}.html").write_text(out, encoding="utf-8")

    print(f"Built {len(posts)} post(s) -> {OUT_DIR}")
    for p in posts:
        print(f"  - {p.date_str or 'undated':>18}  {p.topic}  ({len(p.turns)} turns, {p.word_count} words)")


if __name__ == "__main__":
    build()
