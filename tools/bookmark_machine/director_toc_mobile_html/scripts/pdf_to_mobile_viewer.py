from __future__ import annotations

import argparse
import html
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import fitz
from PIL import Image


SCALE: Final[float] = 1.55
QUALITY: Final[int] = 82


@dataclass(frozen=True, slots=True)
class Bookmark:
    level: int
    title: str
    page: int


@dataclass(frozen=True, slots=True)
class TocItem:
    major: str
    middle: str
    minor: str
    bookmark: Bookmark


def safe_id(value: str) -> str:
    cleaned = re.sub(r"\s+", "-", value.strip())
    cleaned = re.sub(r"[^\w가-힣.-]+", "-", cleaned, flags=re.UNICODE).strip("-")
    return "page-" + (cleaned or "1")


def render_page(page: fitz.Page, output: Path) -> tuple[int, int]:
    pixmap = page.get_pixmap(matrix=fitz.Matrix(SCALE, SCALE), alpha=False)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    image.save(output, "WEBP", quality=QUALITY, method=6)
    return pixmap.width, pixmap.height


def extract_bookmarks(document: fitz.Document) -> list[Bookmark]:
    bookmarks: list[Bookmark] = []
    for item in document.get_toc(simple=True):
        level, title, page = item
        if page <= 0:
            continue
        bookmarks.append(Bookmark(level=int(level), title=str(title), page=int(page)))
    return bookmarks


def normalize_title(value: str) -> str:
    return re.sub(r"[\s()·ㆍ\-\[\]【】]+", "", value)


def visible_bookmarks(bookmarks: list[Bookmark]) -> list[Bookmark]:
    visible: list[Bookmark] = []
    for bookmark in bookmarks:
        title = bookmark.title.strip()
        if title.startswith("목차_") or title in {"목차", "책갈피"}:
            continue
        if title.endswith(".pdf") or "최종검수본" in title:
            continue
        visible.append(bookmark)
    return visible


def find_bookmark(title: str, bookmarks_by_title: dict[str, Bookmark]) -> Bookmark | None:
    normalized = normalize_title(title)
    if normalized in bookmarks_by_title:
        return bookmarks_by_title[normalized]
    for key, bookmark in bookmarks_by_title.items():
        if normalized and (normalized in key or key in normalized):
            return bookmark
    return None


def toc_text_lines(document: fitz.Document) -> list[str]:
    lines: list[str] = []
    for page_index in range(min(6, document.page_count)):
        text = document.load_page(page_index).get_text("text")
        lines.extend(line.strip() for line in text.splitlines() if line.strip())
    return lines


def build_toc_items(document: fitz.Document, bookmarks: list[Bookmark]) -> list[TocItem]:
    visible = visible_bookmarks(bookmarks)
    by_title = {normalize_title(bookmark.title): bookmark for bookmark in visible}
    used: set[str] = set()
    items: list[TocItem] = []
    major = "문서"
    middle = "전체"
    minor = "항목"
    department_names = {"공   통", "공통", "미래산업과", "AI반도체과", "국제협력과", "기업혁신과", "스마트도시과"}

    for line in toc_text_lines(document):
        if re.match(r"^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]\.", line):
            major = line.replace(" ", "")
            middle = "기본현황" if "기본현황" in major else "공통"
            minor = "항목"
            continue
        if line in department_names:
            middle = line.replace(" ", "")
            minor = "항목"
            continue
        if line.startswith("【") and line.endswith("】"):
            minor = line.strip("【】")
            continue

        match = re.match(r"^(?:\d+\.\s*|❍\s*)(.+?)(?:\s*-{2,}.*)?$", line)
        if not match:
            continue
        title = match.group(1).strip()
        bookmark = find_bookmark(title, by_title)
        if bookmark is None or bookmark.title in used:
            continue
        used.add(bookmark.title)
        items.append(TocItem(major=major, middle=middle, minor=minor, bookmark=bookmark))

    for bookmark in visible:
        if bookmark.title not in used:
            items.append(TocItem(major="기타", middle="책갈피", minor="항목", bookmark=bookmark))
    return items


def build_toc(items: list[TocItem]) -> str:
    groups: dict[str, dict[str, dict[str, list[Bookmark]]]] = {}
    for item in items:
        groups.setdefault(item.major, {}).setdefault(item.middle, {}).setdefault(item.minor, []).append(item.bookmark)

    major_blocks: list[str] = []
    for major, middle_groups in groups.items():
        middle_blocks: list[str] = []
        for middle, minor_groups in middle_groups.items():
            minor_blocks: list[str] = []
            for minor, bookmarks in minor_groups.items():
                links = []
                for bookmark in bookmarks:
                    title = html.escape(bookmark.title)
                    links.append(
                        f'<a class="toc-link" href="#page-{bookmark.page}">'
                        f"<span>{title}</span><span>p. {bookmark.page}</span></a>"
                    )
                minor_blocks.append(
                    f'<details class="toc-minor" open><summary>{html.escape(minor)}</summary>'
                    + "".join(links)
                    + "</details>"
                )
            middle_blocks.append(
                f'<details class="toc-middle" open><summary>{html.escape(middle)}</summary>'
                + "".join(minor_blocks)
                + "</details>"
            )
        major_blocks.append(
            f'<details class="toc-major" open><summary>{html.escape(major)}</summary>'
            + "".join(middle_blocks)
            + "</details>"
        )
    return "".join(major_blocks)


def build_pages(page_sizes: list[tuple[int, int]], assets_name: str) -> str:
    pages: list[str] = []
    for index, (width, height) in enumerate(page_sizes, start=1):
        pages.append(
            f'<section class="pdf-page" id="page-{index}">'
            f'<div class="page-label">p. {index}</div>'
            f'<img src="{assets_name}/page-{index:03}.webp" '
            f'width="{width}" height="{height}" alt="PDF page {index}" loading="lazy">'
            "</section>"
        )
    return "\n".join(pages)


def build_html(title: str, toc: str, pages: str) -> str:
    escaped_title = html.escape(title)
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escaped_title}</title>
  <style>
    :root {{
      --bg: rgb(223, 219, 209);
      --paper: rgb(255, 255, 255);
      --ink: rgb(17, 17, 17);
      --muted: rgb(98, 98, 98);
      --line: rgb(212, 208, 200);
      --accent: rgb(29, 95, 150);
      --shadow: rgba(0, 0, 0, .14);
      --radius: 6px;
    }}
    * {{ box-sizing: border-box; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", system-ui, sans-serif;
      line-height: 1.45;
    }}
    .viewer {{
      width: min(100%, 1180px);
      margin: 0 auto;
      padding: 12px;
    }}
    .toc-overlay {{
      position: fixed;
      inset: 0;
      z-index: 30;
      display: none;
      place-items: center;
      padding: 12px;
      background: rgba(0, 0, 0, .42);
    }}
    .toc-overlay:target {{
      display: grid;
    }}
    body:has(.toc-overlay:target) .floating-toc {{
      visibility: hidden;
    }}
    .toc-panel {{
      display: flex;
      flex-direction: column;
      width: min(94vw, 760px);
      max-height: min(82vh, 760px);
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: 0 18px 48px rgba(0, 0, 0, .32);
      overflow: hidden;
    }}
    .toc-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 14px 16px;
      border-bottom: 1px solid var(--line);
      background: rgb(248, 246, 240);
    }}
    .toc-header h1 {{
      margin: 0;
      font-size: 18px;
      letter-spacing: 0;
    }}
    .sr-only {{
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }}
    .toc-close {{
      width: 36px;
      height: 36px;
      border: 1px solid var(--line);
      border-radius: 999px;
      background: rgb(255, 255, 255);
      color: var(--ink);
      font-size: 22px;
      line-height: 1;
    }}
    .toc-search {{
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
      background: rgb(255, 255, 255);
    }}
    .toc-search input {{
      width: 100%;
      min-height: 48px;
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 0 12px;
      background: rgb(250, 250, 248);
      color: var(--ink);
      font: inherit;
      font-size: 16px;
    }}
    .toc-search input:focus {{
      outline: 3px solid rgba(29, 95, 150, .22);
      border-color: var(--accent);
    }}
    .toc-search-status {{
      min-height: 18px;
      margin-top: 6px;
      color: var(--muted);
      font-size: 12px;
    }}
    .toc-empty {{
      padding: 18px 14px 4px;
      color: var(--muted);
      font-size: 14px;
    }}
    .toc-body {{
      overflow: auto;
      padding: 12px 14px 18px;
    }}
    .toc-major,
    .toc-middle,
    .toc-minor {{
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: rgb(255, 255, 255);
      margin: 0 0 8px;
      overflow: hidden;
    }}
    .toc-middle,
    .toc-minor {{
      margin: 6px 8px;
    }}
    summary {{
      cursor: pointer;
      padding: 10px 12px;
      user-select: none;
    }}
    .toc-major > summary {{
      background: rgb(233, 240, 246);
      color: var(--ink);
      font-weight: 800;
    }}
    .toc-middle > summary {{
      background: rgb(244, 241, 232);
      font-weight: 700;
    }}
    .toc-minor > summary {{
      background: rgb(250, 249, 245);
      color: var(--muted);
      font-weight: 700;
      font-size: 14px;
    }}
    .toc-link {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      padding: 9px 12px;
      color: var(--accent);
      text-decoration: none;
      border-top: 1px solid rgb(236, 232, 220);
    }}
    .toc-link span:first-child {{
      min-width: 0;
      overflow-wrap: anywhere;
    }}
    .toc-link span:last-child {{
      flex: 0 0 auto;
      color: var(--muted);
      font-size: 12px;
    }}
    .toc-link[hidden],
    details[hidden],
    .toc-empty[hidden] {{
      display: none;
    }}
    .pdf-page {{
      position: relative;
      margin: 0 auto 12px;
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      box-shadow: 0 8px 22px var(--shadow);
      scroll-margin-top: 10px;
      overflow: hidden;
    }}
    .pdf-page img {{
      display: block;
      width: 100%;
      height: auto;
    }}
    .page-label {{
      position: absolute;
      top: 8px;
      right: 10px;
      z-index: 1;
      padding: 2px 6px;
      border-radius: 4px;
      background: rgba(255, 255, 255, .86);
      color: var(--muted);
      font-size: 12px;
    }}
    .floating-toc {{
      position: fixed;
      display: grid;
      place-items: center;
      right: 14px;
      top: calc(env(safe-area-inset-top, 0px) + 14px);
      z-index: 20;
      width: 116px;
      height: 116px;
      border: 0;
      border-radius: 999px;
      background: var(--accent);
      color: rgb(255, 255, 255);
      box-shadow: 0 6px 18px var(--shadow);
      font-size: 28px;
      font-weight: 800;
    }}
    @media (max-width: 760px) {{
      .viewer {{ padding: 6px; }}
      .toc-overlay {{ align-items: start; padding-top: 72px; }}
      .toc-panel {{ width: calc(100vw - 16px); max-height: calc(100vh - 92px); }}
      .pdf-page {{
        border-radius: 0;
        margin-bottom: 8px;
      }}
    }}
    @media print {{
      body {{ background: white; }}
      .viewer {{ width: 100%; padding: 0; }}
      .toc-overlay, .floating-toc, .page-label {{ display: none; }}
      .pdf-page {{
        box-shadow: none;
        border: 0;
        page-break-after: always;
      }}
    }}
  </style>
</head>
<body>
  <div class="viewer">
    <main>{pages}</main>
  </div>
  <a class="floating-toc" href="#tocOverlay" aria-controls="tocOverlay">목차</a>
  <div class="toc-overlay" id="tocOverlay" role="dialog" aria-modal="true">
    <div class="toc-panel">
      <div class="toc-header">
        <h1>{escaped_title}</h1>
        <a class="toc-close" href="#" aria-label="닫기">×</a>
      </div>
      <div class="toc-search">
        <label class="sr-only" for="tocSearch">목차 검색</label>
        <input id="tocSearch" type="search" placeholder="목차 검색" autocomplete="off">
        <div class="toc-search-status" aria-live="polite"></div>
      </div>
      <div class="toc-empty" hidden>검색 결과가 없습니다.</div>
      <nav class="toc-body" aria-label="문서 목차">{toc}</nav>
    </div>
  </div>
  <script>
    (() => {{
      const input = document.getElementById("tocSearch");
      const status = document.querySelector(".toc-search-status");
      const empty = document.querySelector(".toc-empty");
      const links = Array.from(document.querySelectorAll(".toc-link"));
      const details = Array.from(document.querySelectorAll(".toc-minor, .toc-middle, .toc-major"));
      const normalize = (value) => value.toLowerCase().replace(/\\s+/g, "");

      function setSearchStatus(count, query) {{
        if (!status || !empty) return;
        if (!query) {{
          status.textContent = `${{links.length}}개 목차`;
          empty.hidden = true;
          return;
        }}
        status.textContent = `${{count}}개 검색됨`;
        empty.hidden = count !== 0;
      }}

      function applySearch() {{
        const query = normalize(input ? input.value.trim() : "");
        let visibleCount = 0;

        for (const link of links) {{
          const matched = !query || normalize(link.textContent || "").includes(query);
          link.hidden = !matched;
          if (matched) visibleCount += 1;
        }}

        for (const detail of [...details].reverse()) {{
          const hasVisibleLink = Boolean(detail.querySelector(".toc-link:not([hidden])"));
          detail.hidden = !hasVisibleLink;
          if (query && hasVisibleLink) detail.open = true;
        }}

        setSearchStatus(visibleCount, query);
      }}

      function focusSearch() {{
        if (location.hash !== "#tocOverlay" || !input) return;
        window.setTimeout(() => input.focus({{ preventScroll: true }}), 80);
      }}

      if (!input) return;
      input.addEventListener("input", applySearch);
      window.addEventListener("hashchange", focusSearch);
      applySearch();
      focusSearch();
    }})();
  </script>
</body>
</html>
"""


def convert(pdf_path: Path, output_path: Path) -> None:
    assets_dir = output_path.with_name("pdf_mobile_pages")
    assets_dir.mkdir(parents=True, exist_ok=True)

    with fitz.open(pdf_path) as document:
        bookmarks = extract_bookmarks(document)
        toc_items = build_toc_items(document, bookmarks)
        page_sizes: list[tuple[int, int]] = []
        for page_index in range(document.page_count):
            image_path = assets_dir / f"page-{page_index + 1:03}.webp"
            if image_path.exists():
                with Image.open(image_path) as image:
                    page_sizes.append((image.width, image.height))
            else:
                page_sizes.append(render_page(document.load_page(page_index), image_path))

    toc = build_toc(toc_items)
    pages = build_pages(page_sizes, assets_dir.name)
    output_path.write_text(build_html(pdf_path.stem, toc, pages), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    pdf_path = args.pdf.resolve()
    output_path = (args.output or pdf_path.with_name(pdf_path.stem + "_PDF모바일뷰어.html")).resolve()
    convert(pdf_path, output_path)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
