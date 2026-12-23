"""Build docs/tutorial.html from docs/TUTORIAL.md.

Output is a SINGLE self-contained file (no CDN, no external CSS/JS) so it can
be e-mailed, hosted on intranet, or double-clicked on a fresh machine.

Run:  .venv/bin/python tools/build_tutorial.py
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name, guess_lexer
from pygments.util import ClassNotFound

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "TUTORIAL.md"
DST = ROOT / "docs" / "tutorial.html"


# ----------------------------- markdown setup ----------------------------


def _slug(text: str) -> str:
    """ASCII-ish slug; for CJK we keep characters but URL-encode them."""
    text = re.sub(r"\s+", "-", text.strip())
    text = re.sub(r"[^\w\u4e00-\u9fff\-]", "", text)
    return text or "section"


def _make_md() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "linkify": True, "typographer": False})
    md.enable(["table", "strikethrough"])

    formatter = HtmlFormatter(
        noclasses=True,  # inline styles, so we don't need a separate CSS
        style="default",
        nowrap=False,
    )

    def render_fence(renderer, tokens, idx, options, env):
        token = tokens[idx]
        info = (token.info or "").strip()
        code = token.content
        lang = info.split()[0] if info else ""
        try:
            lexer = get_lexer_by_name(lang) if lang else guess_lexer(code)
        except ClassNotFound:
            try:
                lexer = guess_lexer(code)
            except ClassNotFound:
                return f"<pre><code>{html.escape(code)}</code></pre>"
        return highlight(code, lexer, formatter)

    md.add_render_rule("fence", render_fence)
    return md


def _build_toc(html_body: str) -> tuple[str, str]:
    """Walk the rendered body, add id= to h2/h3 headings, produce a TOC HTML.

    Returns (html_with_ids, toc_html).
    """
    toc_entries: list[tuple[int, str, str]] = []  # (level, text, slug)

    def _replace(match: re.Match[str]) -> str:
        level = int(match.group("level"))
        text = re.sub(r"<[^>]+>", "", match.group("content"))
        slug = _slug(text)
        toc_entries.append((level, text, slug))
        return f'<h{level} id="{slug}">{match.group("content")}</h{level}>'

    new_body = re.sub(
        r"<h(?P<level>[23])>(?P<content>.*?)</h(?P=level)>",
        _replace,
        html_body,
        flags=re.DOTALL,
    )

    items: list[str] = []
    for level, text, slug in toc_entries:
        cls = "toc-h2" if level == 2 else "toc-h3"
        items.append(f'<li class="{cls}"><a href="#{slug}">{html.escape(text)}</a></li>')
    toc_html = "<ul>" + "\n".join(items) + "</ul>"
    return new_body, toc_html


# ----------------------------- HTML template -----------------------------

CSS = """
:root {
  --fg: #1a1a1a;
  --fg-soft: #555;
  --bg: #fdfdfb;
  --bg-soft: #f3f1ec;
  --border: #e3dfd5;
  --accent: #1f6feb;
  --code-bg: #f6f4ef;
  --code-fg: #24292f;
  --quote-bg: #fff7e1;
  --quote-fg: #5e4400;
  --max-width: 760px;
}
@media (prefers-color-scheme: dark) {
  :root {
    --fg: #e6e1cf;
    --fg-soft: #9aa0a6;
    --bg: #1c1e22;
    --bg-soft: #2a2d32;
    --border: #3a3d44;
    --accent: #6ea8fe;
    --code-bg: #25272c;
    --code-fg: #e8e6e3;
    --quote-bg: #2c2517;
    --quote-fg: #f1d990;
  }
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB",
               "Microsoft YaHei", "Helvetica Neue", Helvetica, Arial, sans-serif;
  font-size: 16px;
  line-height: 1.75;
  color: var(--fg);
  background: var(--bg);
  -webkit-font-smoothing: antialiased;
}
.layout {
  display: grid;
  grid-template-columns: 280px 1fr;
  max-width: 1140px;
  margin: 0 auto;
  gap: 32px;
  padding: 32px 24px;
}
aside.toc {
  position: sticky;
  top: 24px;
  align-self: start;
  max-height: calc(100vh - 48px);
  overflow-y: auto;
  border-right: 1px solid var(--border);
  padding-right: 16px;
  font-size: 13px;
}
aside.toc h2 {
  font-size: 12px;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--fg-soft);
  margin: 0 0 8px 0;
  border: 0;
  padding: 0;
}
aside.toc ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
aside.toc li.toc-h2 { margin: 6px 0 2px 0; font-weight: 600; }
aside.toc li.toc-h3 { padding-left: 14px; font-size: 12px; color: var(--fg-soft); }
aside.toc a {
  color: inherit;
  text-decoration: none;
  display: block;
  padding: 2px 4px;
  border-radius: 3px;
}
aside.toc a:hover { background: var(--bg-soft); color: var(--accent); }
aside.toc a.active { background: var(--bg-soft); color: var(--accent); font-weight: 700; }

main.content {
  max-width: var(--max-width);
  min-width: 0;
}
.content h1 {
  font-size: 30px;
  margin: 0 0 8px 0;
  letter-spacing: -.01em;
}
.content h2 {
  font-size: 22px;
  margin: 48px 0 12px 0;
  padding-bottom: 6px;
  border-bottom: 2px solid var(--border);
  letter-spacing: -.01em;
}
.content h3 {
  font-size: 17px;
  margin: 32px 0 8px 0;
  color: var(--accent);
}
.content p { margin: 10px 0; }
.content blockquote {
  margin: 16px 0;
  padding: 10px 16px;
  background: var(--quote-bg);
  color: var(--quote-fg);
  border-left: 3px solid #d6a13b;
  border-radius: 4px;
}
.content blockquote p:first-child { margin-top: 0; }
.content blockquote p:last-child { margin-bottom: 0; }
.content code {
  background: var(--code-bg);
  color: var(--code-fg);
  padding: 2px 6px;
  border-radius: 3px;
  font-family: "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
  font-size: 13.5px;
}
.content pre {
  background: var(--code-bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 14px 16px;
  overflow-x: auto;
  margin: 12px 0;
  line-height: 1.55;
}
.content pre code { background: transparent; padding: 0; }
.content table {
  border-collapse: collapse;
  margin: 12px 0;
  width: 100%;
  font-size: 14px;
}
.content th, .content td {
  border: 1px solid var(--border);
  padding: 8px 12px;
  text-align: left;
  vertical-align: top;
}
.content th {
  background: var(--bg-soft);
  font-weight: 600;
}
.content a {
  color: var(--accent);
  text-decoration: none;
  border-bottom: 1px dotted var(--accent);
}
.content a:hover { border-bottom-style: solid; }
.content hr {
  border: 0;
  height: 1px;
  background: var(--border);
  margin: 36px 0;
}
.content ul, .content ol { padding-left: 24px; }
.content li { margin: 4px 0; }

.banner {
  background: linear-gradient(135deg, #1f6feb 0%, #5f3dc4 100%);
  color: white;
  padding: 14px 18px;
  border-radius: 6px;
  margin-bottom: 24px;
  font-size: 14px;
}
.banner code { background: rgba(255,255,255,.18); color: white; }
.print-only { display: none; }

@media (max-width: 880px) {
  .layout { grid-template-columns: 1fr; padding: 16px; gap: 0; }
  aside.toc { display: none; }
}
@media print {
  aside.toc { display: none; }
  .layout { display: block; max-width: none; padding: 0; }
  main.content { max-width: none; }
  .banner { background: #1f6feb !important; -webkit-print-color-adjust: exact; }
}
"""

JS = """
// highlight TOC item that matches the viewport
(function() {
  const links = Array.from(document.querySelectorAll('aside.toc a'));
  if (!links.length) return;
  const map = new Map();
  links.forEach(a => {
    const id = a.getAttribute('href').slice(1);
    const el = document.getElementById(id);
    if (el) map.set(el, a);
  });
  function update() {
    let bestEl = null;
    let bestTop = -Infinity;
    map.forEach((_a, el) => {
      const top = el.getBoundingClientRect().top;
      if (top < 120 && top > bestTop) {
        bestTop = top;
        bestEl = el;
      }
    });
    links.forEach(a => a.classList.remove('active'));
    if (bestEl) {
      const a = map.get(bestEl);
      a && a.classList.add('active');
      // scroll active item into view in the side nav
      const aside = document.querySelector('aside.toc');
      if (a && aside) {
        const ar = a.getBoundingClientRect();
        const sr = aside.getBoundingClientRect();
        if (ar.top < sr.top || ar.bottom > sr.bottom) {
          a.scrollIntoView({ block: 'nearest' });
        }
      }
    }
  }
  document.addEventListener('scroll', update, { passive: true });
  update();
})();
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<div class="layout">
<aside class="toc">
<h2>目录</h2>
{toc}
</aside>
<main class="content">
<div class="banner">
PromesSpec · 提示词工程生命周期管理 CLI ·
<code>v{version}</code> · 单文件离线版教程
</div>
{body}
<hr />
<p style="color: var(--fg-soft); font-size: 13px; text-align: center;">
本页由 <code>tools/build_tutorial.py</code> 从 <code>docs/TUTORIAL.md</code> 自动生成 ·
{generated_at}
</p>
</main>
</div>
<script>{js}</script>
</body>
</html>
"""


# ------------------------------ main -------------------------------------


def main() -> int:
    from datetime import datetime

    if not SRC.exists():
        print(f"[fail] source not found: {SRC}", file=sys.stderr)
        return 2

    md = _make_md()
    raw = SRC.read_text(encoding="utf-8")
    html_body = md.render(raw)
    html_body, toc = _build_toc(html_body)

    try:
        from promes_spec import __version__ as ver  # type: ignore
    except Exception:
        ver = "0.1.0"

    out = TEMPLATE.format(
        title="PromesSpec 上手教程",
        css=CSS,
        js=JS,
        toc=toc,
        body=html_body,
        version=ver,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    DST.parent.mkdir(parents=True, exist_ok=True)
    DST.write_text(out, encoding="utf-8")
    size_kb = DST.stat().st_size / 1024
    print(f"[ok] wrote {DST.relative_to(ROOT)}  ({size_kb:.1f} KB, self-contained)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
