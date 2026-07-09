"""Render the project's Markdown docs into a small static HTML site.

Usage: python scripts/build_docs_site.py
Outputs ./docs_site/ (README as index.html + one page per doc, with nav).
Serve with:  python -m http.server 8080 --bind 0.0.0.0 --directory docs_site
"""

import html
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs_site"

# (output filename, source path, nav label)
PAGES = [
    ("index.html", ROOT / "README.md", "README"),
    ("architecture.html", ROOT / "docs/ARCHITECTURE.md", "Architecture"),
    ("engine-decisions.html", ROOT / "docs/ENGINE_DECISIONS.md", "Engine Decisions"),
    ("engine-interfaces.html", ROOT / "docs/ENGINE_INTERFACES.md", "Engine Interfaces"),
    ("plan.html", ROOT / "docs/PLAN.md", "Build Plan"),
    ("assignment.html", ROOT / "docs/ASSIGNMENT.md", "Assignment"),
]

CSS = """
:root{--fg:#1b1f24;--muted:#57606a;--bg:#fff;--soft:#f6f8fa;--border:#d0d7de;--accent:#0969da}
@media(prefers-color-scheme:dark){:root{--fg:#e6edf3;--muted:#9198a1;--bg:#0d1117;--soft:#161b22;--border:#30363d;--accent:#4493f8}}
*{box-sizing:border-box}
body{margin:0;font:16px/1.6 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:var(--fg);background:var(--bg)}
nav{position:sticky;top:0;background:var(--soft);border-bottom:1px solid var(--border);padding:12px 20px;display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;z-index:10}
nav .brand{font-weight:700;margin-right:8px}
nav a{color:var(--muted);text-decoration:none;padding:4px 8px;border-radius:6px;font-size:14px}
nav a:hover{background:var(--bg);color:var(--fg)}
nav a.active{color:var(--accent);font-weight:600}
main{max-width:860px;margin:0 auto;padding:32px 24px 80px}
h1,h2,h3{line-height:1.25;margin-top:1.6em}
h1{font-size:2em;border-bottom:1px solid var(--border);padding-bottom:.3em}
h2{font-size:1.5em;border-bottom:1px solid var(--border);padding-bottom:.3em}
code{background:var(--soft);padding:.15em .4em;border-radius:6px;font-size:85%;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
pre{background:var(--soft);border:1px solid var(--border);border-radius:8px;padding:14px;overflow:auto}
pre code{background:none;padding:0}
table{border-collapse:collapse;width:100%;overflow:auto;display:block}
th,td{border:1px solid var(--border);padding:6px 12px;text-align:left}
th{background:var(--soft)}
blockquote{border-left:3px solid var(--border);margin:0;padding:.2em 1em;color:var(--muted)}
a{color:var(--accent)}
"""

TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} — Document Intelligence Studio</title>
<style>{css}</style></head><body>
<nav><span class="brand">📄 Document Intelligence Studio</span>{navlinks}</nav>
<main>{body}</main></body></html>"""


def build() -> None:
    OUT.mkdir(exist_ok=True)
    for out_name, src, _ in PAGES:
        if not src.exists():
            continue
        navlinks = "".join(
            f'<a href="{n}"{" class=\'active\'" if n == out_name else ""}>{html.escape(label)}</a>'
            for n, _, label in PAGES
            if src.exists()
        )
        md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"])
        body = md.convert(src.read_text(encoding="utf-8"))
        page = TEMPLATE.format(
            title=[lbl for n, _, lbl in PAGES if n == out_name][0],
            css=CSS,
            navlinks=navlinks,
            body=body,
        )
        (OUT / out_name).write_text(page, encoding="utf-8")
        print(f"  {src.name} -> docs_site/{out_name}")
    print(f"Built {OUT}")


if __name__ == "__main__":
    build()
