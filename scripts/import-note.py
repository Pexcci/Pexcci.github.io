"""Import one verified Xiaohongshu note into the GitHub Pages checkout.

Usage: python scripts/import-note.py path/to/note.json
With Python 3.9+ and Pillow installed, run this in a clean checkout before
committing. Paths in the image list are relative to the JSON file. Example:

{
  "id": "0123456789abcdef01234567", "title": "笔记标题", "category": "数学",
  "date": "2026-12-10", "url": "https://www.xiaohongshu.com/explore/0123456789abcdef01234567",
  "paragraphs": ["经核对的原文段落"], "images": [{"path": "01.jpg", "sourcePage": 1}]
}

Set either list to [] for text-only or image-only notes. The optional summary
appears on the detail page. Image entries may also be simple path strings.
Existing and permanently excluded IDs are skipped.
"""

import argparse
import json
import os
import re
import shutil
from contextlib import contextmanager
from datetime import date
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit

from PIL import Image


SITE = Path(__file__).resolve().parents[1]
EXCLUDED_IDS = {"6ad9ed610000000024038708"}
EXTENSIONS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
CATALOG = re.compile(
    r'^(?P<opening>(?P<indent>[ \t]*)<div class="resource-groups"[^>]*>)(?P<lf>\r?\n)'
    r'.*?^(?P=indent)</div>', re.MULTILINE | re.DOTALL
)


def required_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing text for {field}")
    return value.strip()


def build_detail(note, input_dir, directory):
    title = required_text(note.get("title"), "title")
    category = required_text(note.get("category"), "category")
    published = date.fromisoformat(note["date"]).isoformat()
    url = required_text(note.get("url") or note.get("noteUrl"), "url")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc not in {"www.xiaohongshu.com", "xiaohongshu.com"}
            or parsed.path.rstrip("/").split("/")[-1] != note["id"]):
        raise ValueError("Use a Xiaohongshu source URL ending in the note ID")
    paragraphs = note.get("paragraphs", [])
    images = note.get("images", [])
    if not isinstance(paragraphs, list) or not isinstance(images, list) or not (paragraphs or images):
        raise ValueError("Provide verified paragraphs, local images or both")
    summary = note.get("summary", "")
    body = [summary] if summary else []
    body.extend(paragraphs)
    text = "\n".join(f'<p>{escape(required_text(p, "paragraph"))}</p>' for p in body)
    links, figures = [], []
    previous_page = 0
    for index, item in enumerate(images, 1):
        if isinstance(item, str):
            item = {"path": item}
        source_page = item.get("sourcePage", index)
        if type(source_page) is not int or source_page <= previous_page:
            raise ValueError("Use positive, increasing source page numbers")
        previous_page = source_page
        source = input_dir / item["path"]
        with Image.open(source) as img:
            img.load()
            if img.format not in EXTENSIONS:
                raise ValueError(f"Unsupported image format for {source}")
            filename = f"{index:02}{EXTENSIONS[img.format]}"
            width, height = img.size
        shutil.copyfile(source, directory / filename)
        caption = f"原帖第 {source_page} 张"
        loading = ' loading="lazy"' if index > 1 else ""
        links.append(f'<li><a href="#p{index}">第 {index} 页</a></li>')
        figures.append(f'''<figure class="note-page" id="p{index}">
        <figcaption><span>{caption}</span><a href="{filename}">查看大图</a></figcaption>
        <a href="{filename}"><img src="{filename}" width="{width}" height="{height}"{loading} decoding="async" alt="{escape(title)}，{caption}" /></a>
      </figure>''')
    toc = ""
    if len(links) > 1:
        toc = f'<details class="page-index"><summary>跳转到指定页（共 {len(links)} 页）</summary><ol>{"".join(links)}</ol></details>'
    document = f'''<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{escape(title)} | 张志强</title>
    <link rel="icon" href="../../assets/icon.svg" type="image/svg+xml" />
    <link rel="stylesheet" href="../../styles.css" />
    <link rel="stylesheet" href="../reader.css" />
  </head>
  <body>
    <a class="skip-link" href="#content">跳到笔记</a>
    <nav class="note-nav" aria-label="主页导航"><div class="note-shell"><a class="home-link" href="../../">张志强</a><a href="../../#resources">学习资源目录</a></div></nav>
    <main class="note-shell" id="content">
      <header class="note-heading">
        <p class="category">{escape(category)}</p>
        <h1>{escape(title)}</h1>
        <div class="note-meta"><time datetime="{published}">{published}</time><a href="{escape(url)}" target="_blank" rel="noreferrer">小红书原文</a></div>
      </header>
      <div class="note-text">{text}</div>
      {toc}
      {chr(10).join(figures)}
      <a class="return-link" href="../../#resources">返回学习资源目录</a>
    </main>
  </body>
</html>
'''
    (directory / "index.html").write_bytes(document.encode("utf-8"))
    return dict(id=note["id"], title=title, category=category, url=url,
                summary=summary, pageUrl=f'notes/{note["id"]}/')


def update_catalog(original, rows, standalone):
    page = original.decode("utf-8")
    matches = list(CATALOG.finditer(page))
    if len(matches) != 1:
        raise ValueError("Expected one resource-groups container in the homepage")
    match = matches[0]
    indent = match["indent"]
    groups = {}
    for row in rows:
        groups.setdefault(row.get("category") or "课程笔记", []).append(row)
    lines = [match["opening"]]
    for category, group in groups.items():
        lines.extend([indent + '  <div class="resource-group">', indent + f'    <h3>{escape(category)}</h3>',
                      indent + '    <ul class="resource-list">'])
        for row in group:
            dest = row.get("pageUrl") or row["url"]
            if standalone:
                dest = urljoin("https://pexcci.github.io/", dest)
            flags = '' if row.get("pageUrl") else ' rel="noreferrer" target="_blank"'
            lines.extend([indent + '      <li>', indent + f'        <a href="{escape(dest)}"{flags}>{escape(row["title"])}</a>',
                          indent + '      </li>'])
        lines.extend([indent + '    </ul>', indent + '  </div>'])
    lines.append(indent + '</div>')
    return (page[:match.start()] + match["lf"].join(lines) + page[match.end():]).encode("utf-8")


@contextmanager
def import_lock(site):
    # Only concurrent importers need to coordinate. A clean checkout has no lock.
    lock = site / ".import-note.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise RuntimeError("Another import is active. If it was interrupted, check git status and remove .import-note.lock.") from None
    try:
        yield
    finally:
        lock.rmdir()


def import_note(source, site):
    note = json.loads(source.read_text(encoding="utf-8-sig"))
    note_id = note["id"]
    if not re.fullmatch(r"[0-9a-f]{24}", note_id):
        raise ValueError("Expected a 24-character lowercase hexadecimal note ID")
    if note_id in EXCLUDED_IDS:
        return "Excluded"
    data_path = site / "resources.json"
    if any(row["id"] == note_id for row in json.loads(data_path.read_bytes())):
        return "Already imported"
    with import_lock(site):
        data = data_path.read_bytes()
        rows = json.loads(data)
        # A concurrent importer could have finished since the read-only check.
        if any(row["id"] == note_id for row in rows):
            return "Already imported"
        target = site / "notes" / note_id
        if target.exists():
            raise FileExistsError(f"Unlisted detail directory exists at {target}")
        with TemporaryDirectory(prefix=".import-note-", dir=site) as tmp:
            stage = Path(tmp)
            detail = stage / "detail"
            detail.mkdir()
            rows.append(build_detail(note, source.parent, detail))
            originals = {"resources.json": data}
            for name in ("index.html", "standalone.html"):
                originals[name] = (site / name).read_bytes()
                updated = update_catalog(originals[name], rows, name == "standalone.html")
                (stage / name).write_bytes(updated)
            (stage / "resources.json").write_bytes((json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            for name, old in originals.items():
                if (site / name).read_bytes() != old:
                    raise RuntimeError(f"{name} changed during import")
                (stage / (name + ".backup")).write_bytes(old)
            changed = []
            detail.rename(target)
            try:
                for name in ("index.html", "standalone.html", "resources.json"):
                    os.replace(stage / name, site / name)
                    changed.append(name)
            except BaseException:
                for name in reversed(changed):
                    os.replace(stage / (name + ".backup"), site / name)
                target.rename(detail)
                raise
    return "Imported"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("note", type=Path, help="Verified note JSON file")
    args = parser.parse_args()
    print(import_note(args.note.resolve(), SITE))
