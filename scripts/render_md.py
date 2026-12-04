#!/usr/bin/env python3
"""LumenPDF render_md.py - render a Markdown document to a styled PDF for review.

Converts a Markdown file (headings, tables, fenced code, lists) to a styled
PDF via the pure-pip stack (markdown + PyMuPDF Story). Adds a review stamp
header (custom text or the default "Prepared for review") and writes a
provenance JSON alongside the PDF (source path, sha256, renderer, date).

Typical use in an audit workflow: render accepted workpapers for manager
review. Pair with the yelp-ia-workpaper skill's validate gates, which call
this script only after the workpaper is accepted.

Usage:
    python3 render_md.py document.md [-o out.pdf] [--stamp "text"]
        [--draft] [--style plain|review]
"""
import argparse
import hashlib
import re
import json
import sys
from datetime import date
from pathlib import Path

try:
    import pymupdf
except ImportError:
    sys.exit("pymupdf required: pip install pymupdf")
try:
    import markdown as mdlib
except ImportError:
    sys.exit("markdown required: pip install markdown")

STYLE = """
<style>
  body { font-family: Helvetica, Arial, sans-serif; font-size: 10pt; }
  h1 { font-size: 15pt; } h2 { font-size: 12pt; color: #1F3864; }
  table { border-collapse: collapse; width: 100%; }
  th { background: #1F3864; color: #fff; text-align: left; padding: 4px 6px; }
  td { border-bottom: 1px solid #ccc; padding: 4px 6px; vertical-align: top; }
  code { font-family: Menlo, monospace; font-size: 8.5pt; }
  .stamp { font-weight: bold; padding: 6px; __STAMPBG__ }
</style>"""

def render(html: str, out: Path) -> None:
    story = pymupdf.Story(html=html)
    mediabox = pymupdf.paper_rect("letter")
    where = mediabox + (36, 36, -36, -36)
    identity = pymupdf.Identity
    rectfn = lambda num, filled: (mediabox, where, identity)
    writer = pymupdf.DocumentWriter(str(out))
    story.write(writer, rectfn)
    writer.close()

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="Markdown file to render")
    ap.add_argument("-o", "--out", help="Output PDF path (default: <stem>_<date>.pdf next to input)")
    ap.add_argument("--stamp", default=None, help="Review stamp text (default: 'Prepared for review -- <date>')")
    ap.add_argument("--draft", action="store_true", help="Yellow DRAFT stamp instead of blue")
    ap.add_argument("--title", default=None, help="Override the document title")
    a = ap.parse_args()

    src = Path(a.input).resolve()
    if not src.exists():
        sys.exit(f"not found: {src}")
    text = src.read_text()
    title = a.title
    if not title:
        m = re.search(r"^# (.+)$", text, re.M)
        title = m.group(1) if m else src.stem
    stamp = a.stamp or f"Prepared for review -- {date.today().isoformat()}"
    if a.draft:
        stamp = "DRAFT - DO NOT USE FOR REVIEW"

    stamp_bg = "background:#ffe08a;" if a.draft else "background:#d9e2f3;"
    style = STYLE.replace("__STAMPBG__", stamp_bg)
    body = mdlib.markdown(text, extensions=["tables", "fenced_code"])
    html = f"<html><head>{style}</head><body><h1>{title}</h1><div class=\"stamp\">{stamp}</div>{body}</body></html>"

    out = Path(a.out) if a.out else src.parent / f"{src.stem}_{date.today().isoformat()}.pdf"
    render(html, out)

    prov = {
        "source_md": str(src),
        "sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
        "rendered": date.today().isoformat(),
        "renderer": "LumenPDF render_md.py (pymupdf Story)",
        "stamp": stamp,
        "draft": bool(a.draft),
    }
    out.with_suffix(".json").write_text(json.dumps(prov, indent=2) + "\n")
    print(f"rendered: {out}" + ("  [DRAFT]" if a.draft else ""))
    return 0

if __name__ == "__main__":
    sys.exit(main())
